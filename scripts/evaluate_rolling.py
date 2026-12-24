"""Rolling evaluation of every model: refit monthly, new films eligible on their release day.

    uv run python scripts/evaluate_rolling.py            # all models, about 12 months of fits

Protocol: src/recsys/evaluation/rolling.py; settings: configs/rolling.yaml. Validation window
only (`rolling_steps` refuses a window that reaches the test set). Results per month and model
group are saved in data/reports/rolling/ and reused; delete that folder after changing a model.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.hybrid_tuning import RequestScores, blended_scores, score_requests
from recsys.evaluation.metrics import ndcg_at_k
from recsys.evaluation.rolling import (
    clustered_difference,
    eligible_ranking,
    evaluate_step,
    summarize,
)
from recsys.models.calibration import calibration_error
from recsys.models.hybrid import HybridWeights
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    build_models,
    film_vectors_by_movie_id,
    load_calibrators,
    load_config,
    load_ratings_and_catalog,
    make_hybrid_ablations,
    make_hybrid_components,
    release_dates_by_movie_id,
    rolling_steps,
)

OUTPUT_DIR = REPO_ROOT / "data" / "reports" / "rolling"
# Models with a cache of their own: slow ones, and ones added after the shared group was run.
SEPARATE_MODELS = ("MF NumPy (SGD)", "MF PyTorch (MSE)", "MF PyTorch (BPR)", "Two-Tower")
REFERENCE = "MF NumPy (ALS)"
# Group -> its models with an answer for a user with no history (reported apart).
NEW_USER_MODELS = {
    "shared": ("Popularity (liked count)", "Bias baseline", "Hybrid (adaptive)"),
    "Two-Tower": ("Two-Tower",),
}


def run(number: int, group: str, output_dir: Path) -> str:
    """One month, one group: "shared" (hybrids and everything they are made of) or one
    separate model. Saves one row per request and model."""
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    step = rolling_steps(ratings, release_dates, "validation", only=number)[0]
    config, eval_config = load_config("rolling"), load_config("evaluation")
    relevant_rating = eval_config["relevant_rating"]
    components = make_hybrid_components(film_vectors_by_movie_id(catalog), relevant_rating)
    models = {name: make() for name, make in build_models(
        catalog, relevant_rating, components).items()
        if (name == group) or (group == "shared" and name not in SEPARATE_MODELS)}  # fmt: skip
    if group == "shared":
        ablations = make_hybrid_ablations(components)
        models |= {f"ablation: {name}": model for name, model in ablations.items()}
    tables = []
    for name, model in models.items():
        model.fit(step.history)
        rows = evaluate_step(
            model, step, release_dates, eval_config["ks"], config["item_count_buckets"]
        )
        tables.append(rows.assign(model=name))
    if group == "shared":
        scores = score_requests(components, step, release_dates)
        write_atomically(
            output_dir / f"step_{number:02d}_scores.npz",
            lambda p: np.savez_compressed(p, **vars(scores)),
        )
    new_user_models = NEW_USER_MODELS.get(group)
    if new_user_models:
        new_users = _new_user_rows({n: models[n] for n in new_user_models}, step, release_dates)
        write_atomically(
            output_dir / f"step_{number:02d}_{_new_users_file(group)}.parquet",
            new_users.to_parquet,
        )
    # Written last: this file is what marks the month as finished.
    write_atomically(
        output_dir / f"step_{number:02d}_{_slug(group)}.parquet", pd.concat(tables).to_parquet
    )
    return f"{step.start.date()} {group}: {len(step.requests)} requests"


def _new_user_rows(models: dict, step, release_dates: pd.Series) -> pd.DataFrame:
    """Users with no usable history: only models with an answer for an unknown user."""
    dates, rows = release_dates.to_dict(), []
    for name, model in models.items():
        ranking = [i.movie_id for i in model.recommend(-1, len(release_dates))]
        for request in step.unknown_user_requests:
            top = eligible_ranking(ranking, request, dates)
            rows.append((name, request.user_id, ndcg_at_k(top, request.liked, 5)))
    return pd.DataFrame(rows, columns=["model", "user_id", "ndcg@5"])


def _new_users_file(group: str) -> str:
    return "new_users" if group == "shared" else f"new_users_{_slug(group)}"


def _slug(group: str) -> str:
    return "".join(c for c in group.lower() if c.isalnum())


def report(output_dir: Path, num_steps: int) -> None:
    config, ks = load_config("rolling"), load_config("evaluation")["ks"]
    buckets = config["item_count_buckets"]
    groups = [_slug(g) for g in ("shared", *SEPARATE_MODELS)]
    rows = pd.concat(
        pd.read_parquet(output_dir / f"step_{n:02d}_{g}.parquet").assign(step=n)
        for n in range(num_steps)
        for g in groups
    )
    by_model = {
        name: table.sort_values(["step", "user_id", "day"])
        for name, table in rows.groupby("model", sort=False)
    }
    first = next(iter(by_model.values()))
    liked = [int(first[f"liked_{b}"].sum()) for b in range(len(buckets) + 1)]
    print(
        f"{len(first):,} requests of {first['user_id'].nunique():,} users. Liked films by "
        f"number of ratings at the last refit: {liked}"
    )
    main_models = {n: t for n, t in by_model.items() if not n.startswith("ablation: ")}
    ablations = {
        n.removeprefix("ablation: "): t for n, t in by_model.items() if n.startswith("ablation: ")
    }
    for tables, reference in ((main_models, REFERENCE), (ablations, "Full adaptive")):
        summary = {}
        for name, table in tables.items():
            mean, error = clustered_difference(
                table["ndcg@5"], tables[reference]["ndcg@5"], table["user_id"]
            )
            summary[name] = {
                **{k: round(v, 4) for k, v in summarize(table, ks, buckets).items()
                   if k in ("ndcg@5", "ndcg@10", "recall@5") or "[" in k},
                f"vs {reference}": f"{mean:+.4f} ± {error:.4f}",
            }  # fmt: skip
        print(f"\n{pd.DataFrame(summary).T.to_string()}")

    print("\nNDCG@5 by month (tuning never saw this window):")
    names = [
        "Bias baseline",
        "Content-based",
        REFERENCE,
        "Two-Tower",
        "Hybrid (fixed)",
        "Hybrid (adaptive)",
    ]
    monthly = {name: by_model[name].groupby("step")["ndcg@5"].mean() for name in names}
    print(pd.DataFrame(monthly).round(3).to_string())

    print("\nNDCG@5 minus another model:")
    for a, b in (
        ("Hybrid (adaptive)", "Hybrid (fixed)"),
        ("Two-Tower", "Hybrid (fixed)"),
        ("Two-Tower", "MF PyTorch (BPR)"),
    ):
        gain, error = clustered_difference(
            by_model[a]["ndcg@5"], by_model[b]["ndcg@5"], by_model[b]["user_id"]
        )
        print(f"  {a} - {b}: {gain:+.4f} ± {error:.4f}")
    new_users = pd.concat(
        pd.read_parquet(output_dir / f"step_{n:02d}_{_new_users_file(group)}.parquet")
        for n in range(num_steps)
        for group in NEW_USER_MODELS
    )
    print("New users (no usable history), NDCG@5:")
    print(new_users.groupby("model")["ndcg@5"].agg(["mean", "size"]).round(4).to_string())
    report_calibration(output_dir, num_steps)


def report_calibration(output_dir: Path, num_steps: int) -> None:
    """Do the probabilities fitted on 2018-2019 still hold in the validation window?"""
    saved = [dict(np.load(output_dir / f"step_{n:02d}_scores.npz")) for n in range(num_steps)]
    scores = RequestScores.concatenate([RequestScores(**s) for s in saved])
    hybrid_config = load_config("hybrid")
    calibrators = load_calibrators(hybrid_config)
    weights = HybridWeights(**hybrid_config["adaptive"])
    total = blended_scores(scores, calibrators, weights)
    rated = scores.eligible & (scores.item_counts > 0)
    new = scores.eligible & (scores.item_counts == 0)
    has_profile = ~np.isnan(scores.content)
    checks = {
        "mf": (calibrators["mf"](scores.mf), rated),
        "bias": (calibrators["bias"](scores.bias), rated),
        "content": (calibrators["content"](scores.content), rated & has_profile),
        "content_new": (calibrators["content_new"](scores.content), new & has_profile),
        "adaptive hybrid": (total, scores.eligible),
    }
    print("\nCalibration on validation: mean predicted P(liked), observed rate, calibration error")
    for name, (p, mask) in checks.items():
        predicted, observed = p[mask], scores.liked[mask]
        print(
            f"  {name:16s} {predicted.mean():.4f}  {observed.mean():.4f}  "
            f"{calibration_error(predicted, observed):.4f}  ({mask.sum():,} pairs)"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=20, help="minutes allowed per fit")
    parser.add_argument("--groups", nargs="*", default=["shared", *SEPARATE_MODELS])
    parser.add_argument("--fit-only", action="store_true", help="fill the cache, no report")
    parser.add_argument("--limit", type=int, help="fit at most this many, then stop")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    num_steps = 12 // load_config("rolling")["step_months"]
    missing = [
        (n, g)
        for g in args.groups
        for n in range(num_steps)
        if not (OUTPUT_DIR / f"step_{n:02d}_{_slug(g)}.parquet").exists()
    ]
    print(f"{num_steps * len(args.groups) - len(missing)} fits saved, {len(missing)} missing")
    missing = missing[: args.limit]
    if missing:
        with ExperimentLock(LOCK_PATH):
            run_jobs(
                {f"month {n + 1}, {g}": (run, (n, g, OUTPUT_DIR)) for n, g in missing},
                args.timeout,
            )
    if not args.fit_only and args.limit is None:
        report(OUTPUT_DIR, num_steps)


if __name__ == "__main__":
    main()
