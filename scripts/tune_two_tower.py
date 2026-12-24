"""Choose the two-tower variant on the tuning window, and write configs/two_tower.yaml.

    uv run python scripts/tune_two_tower.py

Same window and protocol as scripts/tune_hybrid.py: monthly refits inside the training data,
two years before validation starts. The variants and the selection rule are fixed in
configs/experiments/two_tower_tuning.yaml. One job per variant (12 fits); finished variants are
saved in data/reports/two_tower_tuning/ and reused (delete that folder after changing the model).
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.hybrid_tuning import RequestScores, blended_scores, ndcg_per_request
from recsys.evaluation.metrics import ndcg_at_k
from recsys.evaluation.rolling import (
    clustered_difference,
    eligible_ranking,
    evaluate_step,
    summarize,
)
from recsys.models.hybrid import HybridWeights
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    load_calibrators,
    load_config,
    load_ratings_and_catalog,
    make_two_tower,
    release_dates_by_movie_id,
    rolling_steps,
)

OUTPUT_DIR = REPO_ROOT / "data" / "reports" / "two_tower_tuning"


def planned_variants(config: dict) -> dict[str, dict]:
    """Name -> model settings, in the order the selection rule calls simplest first."""
    return {
        f"{name}_{history}": {**config["fixed"], **settings, "history": history}
        for name, settings in config["variants"].items()
        for history in config["history"]
    }


def run_variant(name: str, settings: dict, output_dir: Path) -> str:
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    ks, buckets = load_config("evaluation")["ks"], load_config("rolling")["item_count_buckets"]
    known, new_users, epochs = [], [], []
    for number, step in enumerate(rolling_steps(ratings, release_dates, "tuning")):
        model = make_two_tower(catalog, settings)
        model.fit(step.history)
        epochs.append(len(model.history))
        rows = evaluate_step(model, step, release_dates, ks, buckets)
        known.append(rows.assign(step=number, epochs=len(model.history)))
        ranking = [i.movie_id for i in model.recommend(-1, len(release_dates))]
        dates = release_dates.to_dict()
        new_users += [
            ndcg_at_k(eligible_ranking(ranking, r, dates), r.liked, 5)
            for r in step.unknown_user_requests
        ]
    table = pd.concat(known).assign(new_user_ndcg=float(np.mean(new_users)))
    write_atomically(output_dir / f"{name}.parquet", table.to_parquet)
    return f"{name}: NDCG@5 {table['ndcg@5'].mean():.4f}, epochs per month {epochs}"


def fixed_hybrid_ndcg() -> np.ndarray:
    """The fixed hybrid on the same requests, from the scores saved by tune_hybrid.py. For
    context only: the hybrid was calibrated on these requests, so it is flattered here."""
    folder = REPO_ROOT / "data" / "reports" / "hybrid_tuning"
    names = RequestScores.__dataclass_fields__
    saved = [np.load(path) for path in sorted(folder.glob("step_*.npz"))]
    scores = RequestScores.concatenate([RequestScores(**{n: s[n] for n in names}) for s in saved])
    config = load_config("hybrid")
    blended = blended_scores(scores, load_calibrators(config), HybridWeights(**config["fixed"]))
    return ndcg_per_request(blended, scores, 5)


def choose(tables: dict[str, pd.DataFrame]) -> str:
    """The first (simplest) variant within one clustered standard error of the best."""
    best = max(tables, key=lambda name: tables[name]["ndcg@5"].mean())
    for name, table in tables.items():
        behind, error = clustered_difference(
            tables[best]["ndcg@5"], table["ndcg@5"], table["user_id"]
        )
        if behind <= error:
            return name
    raise AssertionError("the best variant is always within its own error")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=15, help="minutes allowed per variant")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    variants = planned_variants(load_config("experiments/two_tower_tuning"))
    missing = {n: s for n, s in variants.items() if not (OUTPUT_DIR / f"{n}.parquet").exists()}
    if missing:
        with ExperimentLock(LOCK_PATH):
            run_jobs(
                {n: (run_variant, (n, s, OUTPUT_DIR)) for n, s in missing.items()}, args.timeout
            )
    tables = {name: pd.read_parquet(OUTPUT_DIR / f"{name}.parquet") for name in variants}

    chosen = choose(tables)
    best = max(tables, key=lambda name: tables[name]["ndcg@5"].mean())
    hybrid = fixed_hybrid_ndcg()
    buckets = load_config("rolling")["item_count_buckets"]
    rows = {}
    for name, table in tables.items():
        difference, error = clustered_difference(
            table["ndcg@5"], tables[best]["ndcg@5"], table["user_id"]
        )
        summary = summarize(table, [5], buckets)
        rows[name] = {
            "ndcg@5": round(summary["ndcg@5"], 4),
            "vs best": f"{difference:+.4f} ± {error:.4f}",
            **{k: round(v, 3) for k, v in summary.items() if "[" in k},
            "new users": round(table["new_user_ndcg"].iloc[0], 4),
            "epochs": round(table.groupby("step")["epochs"].first().mean(), 1),
        }
    first = tables[best]
    print(f"\n{len(first):,} requests, {first['user_id'].nunique():,} users (tuning window)")
    print(pd.DataFrame(rows).T.to_string())
    gain, error = clustered_difference(tables[chosen]["ndcg@5"], hybrid, first["user_id"])
    print(f"Best: {best}. Chosen (simplest within one standard error): {chosen}")
    print(f"Fixed hybrid on the same requests (calibrated on them): {hybrid.mean():.4f}")
    print(f"{chosen} minus fixed hybrid: {gain:+.4f} ± {error:.4f}")

    header = (
        "# Two-tower model (src/recsys/models/two_tower.py), from scripts/tune_two_tower.py:\n"
        "# change the variants there and rerun instead of editing. Chosen on the tuning window\n"
        f"# 2018-07 to 2019-07 (inside the training data); validation was not used.\n"
        f"# Variant: {chosen}.\n"
    )
    path = REPO_ROOT / "configs" / "two_tower.yaml"
    path.write_text(header + yaml.safe_dump(variants[chosen], sort_keys=False))


if __name__ == "__main__":
    main()
