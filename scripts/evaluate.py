"""Evaluate every model on the same split and print the results table.

Usage:
    uv run python scripts/evaluate.py           # validation: fit on train, score validation
    uv run python scripts/evaluate.py --final   # test: fit on train + validation, score test
    uv run python scripts/evaluate.py --ablation                   # hybrid, one part off at a time
    uv run python scripts/evaluate.py --models Two-Tower --reference "Hybrid (fixed)"  # only these
    uv run python scripts/evaluate.py --availability none          # original protocol
    uv run python scripts/evaluate.py --availability window_start  # T0 only
    uv run python scripts/evaluate.py --availability window_end    # T1 only

The test set is for the final results table only: use --final once, at the end.
"""

import argparse
import pickle
import shutil
import time

import numpy as np
import pandas as pd

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.evaluator import (
    ScenarioReport,
    evaluate_rating_prediction,
    evaluate_scenarios,
)
from recsys.evaluation.protocol import make_evaluation_data
from recsys.pipeline import (
    LOCK_PATH,
    RATING_MODELS,
    REPO_ROOT,
    AlreadyFitted,
    build_models,
    film_vectors_by_movie_id,
    load_config,
    load_ratings_and_catalog,
    make_hybrid_ablations,
    make_hybrid_components,
    release_dates_by_movie_id,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--final", action="store_true", help="score the test set (once, at the end)"
    )
    parser.add_argument(
        "--availability",
        choices=["both", "window_start", "window_end", "none"],
        default=None,
        help="which titles may be recommended (default: configs/evaluation.yaml): both = T0 "
        "(primary) and T1; none = original protocol, no release dates",
    )
    parser.add_argument(
        "--ablation", action="store_true", help="score the hybrid with one part removed at a time"
    )
    parser.add_argument("--models", nargs="*", help="score only these (and the reference)")
    parser.add_argument("--reference", help="model the others are compared with, user by user")
    parser.add_argument("--timeout", type=float, default=60, help="minutes allowed in total")
    parser.add_argument(
        "--resume", action="store_true", help="reuse models finished by an interrupted run"
    )
    args = parser.parse_args()
    with ExperimentLock(LOCK_PATH):  # one process, at most 2 cores, see recsys/compute.py
        run_jobs({"evaluate": (evaluate_all, (args,))}, args.timeout)


def evaluate_all(args: argparse.Namespace) -> None:
    is_final = args.final

    data_config, eval_config = load_config("data"), load_config("evaluation")
    ratings, catalog = load_ratings_and_catalog()
    films = catalog.dropna(subset=["movie_id"])
    release_dates = release_dates_by_movie_id(catalog)
    title_of = dict(zip(films["movie_id"].astype(int), films["title"], strict=True))
    modes = AVAILABILITY_RUNS[args.availability or eval_config["availability"]]
    scenarios = {}
    for mode in modes:
        scenarios[mode] = make_evaluation_data(
            ratings,
            eval_config["validation_start"],
            eval_config["test_start"],
            data_config["min_user_ratings"],
            data_config["min_movie_ratings"],
            final=is_final,
            release_dates=None if mode == "none" else release_dates,
            test_end=eval_config["test_end"],
            availability="window_end" if mode == "none" else mode,
        )
    history = next(iter(scenarios.values())).history
    # T0 and T1 differ only in which films may be recommended: same history, fit once.
    assert all(data.history.equals(history) for data in scenarios.values())
    data = next(iter(scenarios.values()))
    print(
        f"History: {data.num_history_ratings_before_filter:,} ratings before the activity rules, "
        f"{len(history):,} after ({history['user_id'].nunique():,} users). "
        f"Scoring on {data.target_name}: {len(data.target):,} ratings. "
        f"Pre-release ratings dropped: {data.num_pre_release_ratings_dropped}."
    )

    reports: dict[str, dict[str, ScenarioReport]] = {mode: {} for mode in modes}
    rating_results, fit_seconds = {}, {}
    if args.ablation:
        film_vectors = film_vectors_by_movie_id(catalog)
        components = make_hybrid_components(film_vectors, eval_config["relevant_rating"])
        variants = make_hybrid_ablations(components)
        models = {name: lambda name=name: variants[name] for name in variants}
    else:
        models = build_models(catalog, eval_config["relevant_rating"])
    reference = args.reference or ("Full adaptive" if args.ablation else "MF NumPy (ALS)")
    wanted = {*(args.models or models), reference}
    if unknown := wanted - set(models):
        raise SystemExit(f"Unknown models {sorted(unknown)}; choose from {list(models)}")
    models = {name: make for name, make in models.items() if name in wanted}
    # Finished models are saved until the whole table is printed. They are reused only with
    # --resume, so a result from older code or settings cannot slip in unnoticed.
    run_name = f"{data.target_name}_{'-'.join(modes)}_{'ablation' if args.ablation else 'models'}"
    checkpoint_dir = REPO_ROOT / "data" / "reports" / "evaluate_unfinished" / run_name
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    for number, (name, make_model) in enumerate(models.items(), start=1):
        checkpoint = checkpoint_dir / f"{number:02d}.pkl"
        if args.resume and checkpoint.exists():
            saved = pickle.loads(checkpoint.read_bytes())
            assert saved["name"] == name
            fit_seconds[name] = saved["fit_seconds"]
            for mode in modes:
                reports[mode][name] = saved["reports"][mode]
            if saved["rating"] is not None:
                rating_results[name] = saved["rating"]
            print(f"{name} ({number}/{len(models)}): reused", flush=True)
            continue
        print(f"{name} ({number}/{len(models)}): fitting", flush=True)
        model = make_model()
        start = time.perf_counter()
        model.fit(history)
        fit_seconds[name] = time.perf_counter() - start
        for mode, mode_data in scenarios.items():
            candidates = set(mode_data.candidate_movie_ids or release_dates.index)
            reports[mode][name] = evaluate_scenarios(
                AlreadyFitted(model),
                history,
                mode_data.target,
                candidates,
                eval_config["ks"],
                eval_config["relevant_rating"],
                mode_data.unavailable_movie_ids,
            )
        if name in RATING_MODELS:
            rating_results[name] = evaluate_rating_prediction(
                AlreadyFitted(model),
                history,
                data.target,
                eval_config["rating_min"],
                eval_config["rating_max"],
            )
        saved = {
            "name": name,
            "fit_seconds": fit_seconds[name],
            "reports": {mode: reports[mode][name] for mode in modes},
            "rating": rating_results.get(name),
        }
        write_atomically(
            checkpoint, lambda path, saved=saved: path.write_bytes(pickle.dumps(saved))
        )
    for mode, mode_data in scenarios.items():
        print(f"\n=== {MODE_TITLES[mode]}")
        if mode_data.availability_cutoff:
            print(
                f"Candidates: films released before {mode_data.availability_cutoff}: "
                f"{len(mode_data.candidate_movie_ids)} of {len(release_dates)}; excluded: "
                f"{sorted(title_of[m] for m in mode_data.unavailable_movie_ids)}"
            )
        print_tables(reports[mode], rating_results, fit_seconds)
        print_paired(reports[mode], reference)
    shutil.rmtree(checkpoint_dir)


AVAILABILITY_RUNS = {
    "both": ["window_start", "window_end"],
    "window_start": ["window_start"],
    "window_end": ["window_end"],
    "none": ["none"],
}
MODE_TITLES = {
    "window_start": "T0 (primary): real-time list, only films released before the cutoff",
    "window_end": "T1 (window): list shown through the window, films released before it ends",
    "none": "Original protocol: every catalog film, no release dates",
}


def print_paired(reports: dict[str, ScenarioReport], reference: str) -> None:
    """NDCG@5 of every model minus the reference, with the paired standard error over users."""
    print(f"NDCG@5 minus {reference} (paired, ± standard error):")
    base = reports[reference].full.per_user_ndcg
    for name, report in reports.items():
        difference = report.full.per_user_ndcg - base
        error = difference.std(ddof=1) / np.sqrt(len(difference))
        print(f"  {name:26s} {difference.mean():+.4f} ± {error:.4f}")


def print_tables(
    reports: dict[str, ScenarioReport], rating_results: dict, fit_seconds: dict[str, float]
) -> None:
    rows = {}
    for name, report in reports.items():
        rows[name] = {
            "NDCG@5": report.full.metrics["ndcg@5"],
            "NDCG@10": report.full.metrics["ndcg@10"],
            "P@5": report.full.metrics["precision@5"],
            "R@5": report.full.metrics["recall@5"],
            "warm NDCG@5": report.warm.metrics["ndcg@5"],
            "cold R@5 (in full)": report.cold_in_full.metrics["recall@5"],
            "cold-only NDCG@5": report.cold_only.metrics["ndcg@5"],
            "coverage@5": report.full.coverage[5],
            "RMSE": rating_results[name].rmse if name in rating_results else np.nan,
            "MAE": rating_results[name].mae if name in rating_results else np.nan,
            "fit s": fit_seconds[name],
            "ms/user": report.recommend_ms_per_user,
        }
    print(pd.DataFrame(rows).T.round(4).to_string(na_rep="n/a"))

    any_report = next(iter(reports.values()))
    print(f"\nNew users skipped (no history): {any_report.num_new_users_skipped:,}")
    print("Per scenario (same for every model): users / candidate films / liked pairs")
    for label in ("full", "warm", "cold_only"):
        part = getattr(any_report, label)
        print(
            f"  {label:10s} {part.num_users:5,} / {part.num_candidates:3} / {part.num_relevant:,}"
        )
    print("Hits in the top 5 (full | warm | cold in full):")
    for name, report in reports.items():
        print(
            f"  {name:26s} {report.full.num_hits[5]:5,} | {report.warm.num_hits[5]:5,} | "
            f"{report.cold_in_full.num_hits[5]:5,}"
        )
    for name, result in rating_results.items():
        print(
            f"Rating prediction, {name}: {result.num_ratings:,} ratings "
            f"({result.num_ratings_of_new_films:,} of films with no rating in history)"
        )


if __name__ == "__main__":
    main()
