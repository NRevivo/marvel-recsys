"""Calibrate and tune the hybrid on the tuning window, and write configs/hybrid.yaml.

    uv run python scripts/tune_hybrid.py            # fits the components monthly (cached)

The tuning window (configs/rolling.yaml) lies inside the training data and ends two years
before validation starts, so validation says how good the hybrid is, not how well it was tuned
to validation. Grid: configs/experiments/hybrid_tuning.yaml.
"""

import argparse
import itertools
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.hybrid_tuning import (
    RequestScores,
    blended_scores,
    fit_calibrators,
    ndcg_per_request,
    score_requests,
)
from recsys.evaluation.metrics import ndcg_at_k
from recsys.evaluation.rolling import clustered_difference, eligible_ranking
from recsys.models.hybrid import HybridWeights
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    film_vectors_by_movie_id,
    load_config,
    load_ratings_and_catalog,
    make_hybrid_components,
    release_dates_by_movie_id,
    rolling_steps,
)

OUTPUT_DIR = REPO_ROOT / "data" / "reports" / "hybrid_tuning"


def run_step(number: int, path: Path) -> str:
    """Fit the components at the start of one month and save every request's scores."""
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    step = rolling_steps(ratings, release_dates, "tuning", only=number)[0]
    relevant_rating = load_config("evaluation")["relevant_rating"]
    components = make_hybrid_components(film_vectors_by_movie_id(catalog), relevant_rating)
    components.fit(step.history)
    scores = score_requests(components, step, release_dates)
    arrays = {**vars(scores), **new_user_ndcg(components, step, release_dates)}
    write_atomically(path, lambda p: np.savez_compressed(p, **arrays))
    return f"{step.start.date()}: {len(step.requests)} requests, MF {len(components.mf.history)}"


def new_user_ndcg(components, step, release_dates) -> dict[str, np.ndarray]:
    """NDCG@5 of bias and popularity for users with no usable history."""
    dates = release_dates.to_dict()
    result = {}
    for name in ("bias", "popularity"):
        ranking = [i.movie_id for i in getattr(components, name).recommend(-1, len(release_dates))]
        result[f"new_user_{name}"] = np.array(
            [
                ndcg_at_k(eligible_ranking(ranking, r, dates), r.liked, 5)
                for r in step.unknown_user_requests
            ]
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=20, help="minutes allowed per month")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    paths = {n: OUTPUT_DIR / f"step_{n:02d}.npz" for n in range(12)}
    missing = {n: p for n, p in paths.items() if not p.exists()}
    if missing:
        with ExperimentLock(LOCK_PATH):
            run_jobs({p.stem: (run_step, (n, p)) for n, p in missing.items()}, args.timeout)
    saved = [dict(np.load(path)) for path in paths.values()]
    new_users = {
        name: np.concatenate([s.pop(f"new_user_{name}") for s in saved]).mean()
        for name in ("bias", "popularity")
    }
    scores = RequestScores.concatenate([RequestScores(**s) for s in saved])
    calibrators = fit_calibrators(scores)

    grid = load_config("experiments/hybrid_tuning")
    rows = []
    for alpha, item_prior, user_prior in itertools.product(
        grid["cf_weight"], grid["item_prior"], grid["user_prior"]
    ):
        weights = HybridWeights(alpha, item_prior, user_prior)
        ndcg = ndcg_per_request(blended_scores(scores, calibrators, weights), scores, 5)
        rows.append({**{k: getattr(weights, k) for k in grid}, "ndcg": ndcg.mean(), "per": ndcg})
    table = pd.DataFrame(rows)
    is_fixed = (table["item_prior"] == 0) & (table["user_prior"] == 0)
    fixed, adaptive = (t.loc[t["ndcg"].idxmax()] for t in (table[is_fixed], table))

    print(f"\n{len(scores.user_ids):,} requests, {len(set(scores.user_ids)):,} users")
    print("Calibration (P = sigmoid(slope * z + intercept)):")
    for name, c in calibrators.items():
        print(f"  {name:12s} slope {c.slope:+.3f}  intercept {c.intercept:+.3f}")
    print("Fixed hybrid, NDCG@5 by cf_weight:")
    print(table[is_fixed].set_index("cf_weight")["ndcg"].round(4).to_string())
    print("Adaptive hybrid, best 8:")
    print(table.drop(columns="per").nlargest(8, "ndcg").round(4).to_string(index=False))
    gain = clustered_difference(adaptive["per"], fixed["per"], scores.user_ids)
    print(f"Adaptive - fixed: {gain[0]:+.4f} ± {gain[1]:.4f} (SE clustered by user)")
    print(f"New users, NDCG@5: { {k: round(float(v), 4) for k, v in new_users.items()} }")

    chosen = {
        "fixed": {k: float(fixed[k]) for k in ("cf_weight",)},
        "adaptive": {k: float(adaptive[k]) for k in grid},
        "new_user_component": max(new_users, key=new_users.get),
        "calibration": {name: asdict(c) for name, c in calibrators.items()},
    }
    header = (
        "# Hybrid recommender (src/recsys/models/hybrid.py). Written by scripts/tune_hybrid.py:\n"
        "# change the grid and rerun instead of editing. Everything here was chosen on the tuning\n"
        "# window 2018-07 to 2019-07 (inside the training data); validation was not used.\n"
    )
    (REPO_ROOT / "configs" / "hybrid.yaml").write_text(
        header + yaml.safe_dump(chosen, sort_keys=False)
    )
    table.drop(columns="per").to_json(OUTPUT_DIR / "grid.json", orient="records", indent=1)
    (OUTPUT_DIR / "chosen.json").write_text(json.dumps(chosen, indent=1))


if __name__ == "__main__":
    main()
