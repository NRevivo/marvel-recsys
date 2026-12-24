"""Rerun the matrix factorization experiments behind the reported results.

    uv run python scripts/run_experiments.py mf_search          # NumPy, SGD and ALS, 24 runs
    uv run python scripts/run_experiments.py torch_mf           # PyTorch, MSE and BPR, 11 runs
    uv run python scripts/run_experiments.py mf_learning_rate   # training objective only
    uv run python scripts/run_experiments.py two_tower          # two-tower ladder, 3 seeds
    uv run python scripts/run_experiments.py mf_search --only k32_l0.1   # a subset
    uv run python scripts/run_experiments.py mf_search --check           # compare, do not train

One run at a time on at most 2 cores (src/recsys/compute.py). Settings and seeds:
configs/experiments/<name>.yaml. Output (data/reports/<name>/, not in git): one JSON per run
(metrics, per-user NDCG, training history) plus training_curves.png. A run that already has its
JSON is skipped, so an interrupted search continues where it stopped.
At the end every finished run is compared with reports/reference/<name>.json, the numbers
reported in the documentation. Validation only: this script has no access to the test set.
"""

import argparse
import json
import time
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.evaluator import evaluate_rating_prediction, evaluate_scenarios
from recsys.models.mf import MatrixFactorization
from recsys.models.torch_mf import TorchMF
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    SCENARIOS,
    AlreadyFitted,
    load_config,
    load_ratings_and_catalog,
    make_two_tower,
    release_dates_by_movie_id,
    validation_data,
)

matplotlib.use("Agg")  # files only, no window

EXPERIMENTS = ("mf_search", "torch_mf", "mf_learning_rate", "two_tower")
COMPARED = ("epochs", "final_objective", "val_rmse", "T0_ndcg5", "T1_ndcg5")


def planned_runs(config: dict) -> dict[str, dict]:
    """Run name -> model settings, for every variant and seed of the experiment config."""
    runs = {}
    for name, settings in config["variants"].items():
        settings = dict(settings)
        for seed in settings.pop("seeds", config["seeds"]):
            runs[f"{name}_s{seed}"] = {**config["fixed"], **settings, "seed": seed}
    return runs


def execute(name: str, settings: dict, config: dict, output_dir: Path) -> str:
    """Train one model, score it on validation (T0 and T1) and save its JSON."""
    eval_config = load_config("evaluation")
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    scenarios = {
        label: validation_data(ratings, release_dates, mode) for label, mode in SCENARIOS.items()
    }
    history = scenarios["T0"].history
    if config["model"] == "numpy_mf":
        model = MatrixFactorization(**settings)
    elif config["model"] == "two_tower":
        model = make_two_tower(catalog, settings)
    else:
        model = TorchMF(**settings, release_dates=release_dates)
    start = time.perf_counter()
    model.fit(history)
    result = {
        "settings": settings,
        "fit_seconds": time.perf_counter() - start,
        "epochs": len(model.history),
        "converged": model.converged,
        "final_objective": model.history[-1]["objective"],
        "history": model.history,
    }
    if not config.get("training_only"):
        fitted = AlreadyFitted(model)
        if hasattr(model, "predict") and settings.get("loss") != "bpr":
            errors = evaluate_rating_prediction(fitted, history, scenarios["T0"].target)
            result |= {"val_rmse": errors.rmse, "val_mae": errors.mae}
        for label, data in scenarios.items():
            full = evaluate_scenarios(
                fitted,
                history,
                data.target,
                set(data.candidate_movie_ids),
                eval_config["ks"],
                eval_config["relevant_rating"],
                data.unavailable_movie_ids,
            ).full
            result[f"{label}_ndcg5"] = full.metrics["ndcg@5"]
            result[f"{label}_metrics"] = full.metrics
            result[f"{label}_per_user_ndcg5"] = full.per_user_ndcg.tolist()
    write_atomically(output_dir / f"{name}.json", lambda p: p.write_text(json.dumps(result)))
    return f"{name}: {result['epochs']} epochs, J {result['final_objective']:.5f}, " + (
        f"T0 {result['T0_ndcg5']:.4f}, T1 {result['T1_ndcg5']:.4f}"
        if "T0_ndcg5" in result
        else "training only"
    )


def plot_curves(results: dict[str, dict], path: Path) -> None:
    """Training curves of the first seed of each variant, one panel per logged quantity."""
    labels = {
        "objective": "Training objective",
        "held_out_loss": "Loss on held-out users",
        "gradient_norm": "Gradient norm",
        "factor_term_std": "Spread of the taste term p·q",
        "learning_rate": "Learning rate",
    }
    first = {n: r for n, r in results.items() if n.endswith("_s42")} or results
    logged = next(iter(first.values()))["history"][0]
    panels = [key for key in labels if key in logged]
    figure, axes = plt.subplots(1, len(panels), figsize=(5 * len(panels), 4.2), squeeze=False)
    for axis, key in zip(axes[0], panels, strict=True):
        for name, result in first.items():
            points = [(h["epoch"], h[key]) for h in result["history"] if h[key] is not None]
            if points:
                style = "--" if name.startswith("als") else "-"
                axis.plot(*zip(*points, strict=True), style, label=name.removesuffix("_s42"))
        axis.set(title=labels[key], xlabel="epoch (ALS: sweep)")
        if key in ("gradient_norm", "learning_rate"):
            axis.set_yscale("log")
        axis.grid(alpha=0.3)
    axes[0][0].legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def compare(results: dict[str, dict], reference: dict[str, dict]) -> float:
    """Print reproduced minus reported per run; return the largest NDCG@5 difference."""
    worst = 0.0
    print(f"\n{'run':22s}" + "".join(f"{key:>28s}" for key in COMPARED))
    for name, result in results.items():
        cells = []
        for key in COMPARED:
            if key not in result or key not in reference.get(name, {}):
                cells.append(f"{'-':>28s}")
                continue
            new, old = result[key], reference[name][key]
            if key.endswith("ndcg5"):
                worst = max(worst, abs(new - old))
            shown = f"{new}" if key == "epochs" else f"{new:.5f}"
            cells.append(f"{f'{shown} ({new - old:+.1e})':>28s}")
        print(f"{name:22s}" + "".join(cells))
    print(f"{len(results)} runs; largest NDCG@5 difference from the reported value: {worst:.1e}")
    return worst


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("experiment", choices=EXPERIMENTS)
    parser.add_argument("--only", default="", help="run only names containing this text")
    parser.add_argument("--timeout", type=float, default=30, help="minutes allowed per run")
    parser.add_argument("--check", action="store_true", help="compare saved runs, train nothing")
    args = parser.parse_args()

    config = load_config(f"experiments/{args.experiment}")
    output_dir = REPO_ROOT / "data" / "reports" / args.experiment
    output_dir.mkdir(parents=True, exist_ok=True)
    runs = {n: s for n, s in planned_runs(config).items() if args.only in n}
    missing = {n: s for n, s in runs.items() if not (output_dir / f"{n}.json").exists()}
    if missing and not args.check:
        jobs = {n: (execute, (n, s, config, output_dir)) for n, s in missing.items()}
        with ExperimentLock(LOCK_PATH):
            run_jobs(jobs, args.timeout)
    results = {
        name: json.loads((output_dir / f"{name}.json").read_text())
        for name in runs
        if (output_dir / f"{name}.json").exists()
    }
    if not results:
        raise SystemExit("No finished runs. Run without --check first.")
    plot_curves(results, output_dir / "training_curves.png")
    reference_path = REPO_ROOT / "reports" / "reference" / f"{args.experiment}.json"
    if reference_path.exists():
        compare(results, json.loads(reference_path.read_text()))
    else:
        print(f"No reported numbers yet ({reference_path.name}): nothing to compare with")
    _print_seed_summary(results)


def _print_seed_summary(results: dict[str, dict]) -> None:
    groups: dict[str, list[dict]] = {}
    for name, result in results.items():
        groups.setdefault(name.rsplit("_s", 1)[0], []).append(result)
    for name, runs in groups.items():
        if "T0_ndcg5" in runs[0]:
            t0, t1 = ([r[f"{t}_ndcg5"] for r in runs] for t in ("T0", "T1"))
            print(
                f"{name:18s} {len(runs)} seeds  T0 NDCG@5 {np.mean(t0):.4f} (min {min(t0):.4f}, "
                f"max {max(t0):.4f})  T1 {np.mean(t1):.4f}"
            )


if __name__ == "__main__":
    main()
