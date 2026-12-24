"""Does the server compute the same recommendations as the offline evaluation?

    uv run python scripts/export_model.py                       # first: both artifacts
    uv run python scripts/export_model.py --cutoff 2021-07-01
    uv run python scripts/check_serving_parity.py

Two different questions:

1. Same formula? (`frozen`) The offline HybridRecommender and the artifact loaded from disk get
   the same users, the same ratings and the same frozen parameters. Differences must be
   floating-point noise. The fold-in is compared twice: with one offline ALS user step on the
   frozen film vectors (must agree), and with the user vector training ended with. The second
   has a real gap: ALS updates users, then films, so stored user vectors belong to the film
   vectors of half a sweep earlier.
2. Same quality for picks? (`picks`) The onboarding simulation retrains everything with the
   picks as extra users. The server cannot; it folds them in. Both are scored on the T0
   validation users. Here the parameters differ by design, so the numbers may differ too.

It also measures the fallback for picks without ratings, by hiding the picks from the
collaborative part. Validation only; the test set is never loaded into any of this.
Fitted models are kept in data/reports/serving/, so a rerun takes seconds.
"""

import argparse
import json
import pickle

import numpy as np
import pandas as pd
from evaluate_picks import PICKS, PicksData, make_picks_data
from export_model import ARTIFACTS, FITTED

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.export import build_artifact, load_training_history
from recsys.models.hybrid import HybridComponents, HybridRecommender
from recsys.pipeline import (
    LOCK_PATH,
    film_vectors_by_movie_id,
    load_config,
    make_hybrid_components,
    make_hybrids,
    title_vectors,
)
from recsys.serving.artifact import load_artifact
from recsys.serving.scorer import HybridScorer

CUTOFFS = ("2021-07-01", "2022-07-01")
NUM_USERS = 2000
SEED = 42
TOP = 10


# ------------------------------------------------------------------ 1. frozen parameters
def compare_frozen(
    offline: HybridRecommender, scorer: HybridScorer, history: pd.DataFrame, users: list[int]
) -> dict:
    """Largest differences between offline and serving over `users` (each liked >= 1 film)."""
    components, artifact = offline.components, scorer.artifact
    mf, rated = components.mf, artifact.num_rated
    row_of = {t["movie_id"]: row for row, t in enumerate(artifact.manifest["titles"][:rated])}
    films = pd.Index(components.movie_ids)
    offline_rated = films.get_indexer(list(row_of))
    unrated = [t for t in artifact.manifest["titles"][rated:] if t["movie_id"] is not None]
    offline_unrated = films.get_indexer([t["movie_id"] for t in unrated])
    unrated_rows = np.arange(rated, rated + len(unrated))
    relevant = components.popularity.min_rating

    by_user = history[history["user_id"].isin(users)].groupby("user_id")
    gaps = {key: [] for key in ("score", "als_step", "trained_vector", "folded_score")}
    same = {key: [] for key in ("top", "folded_top", "unrated_order")}
    crowded = []  # offline top 5 holds a film without ratings (serving keeps those apart)
    for user in users:
        own = by_user.get_group(user)
        rows = np.array([row_of[m] for m in own["movie_id"]])
        stars = own["rating"].to_numpy(dtype=float)
        similarity = scorer.similarity(np.sort(rows[stars >= relevant]))
        expected = offline.contributions(user).to_numpy().sum(axis=1)
        reference = expected[offline_rated]
        trained = mf.user_factors[mf.user_ids.get_loc(user)]

        served = sum(scorer.score_parts(trained, similarity).values())
        gaps["score"].append(np.abs(served - reference).max())
        same["top"].append(_top(served, rows) == _top(reference, rows))

        vector, bias = scorer.fold_in(rows, stars)
        target = stars - mf.global_mean - mf.item_bias[rows]
        step_vector, step_bias = mf._solve_block(
            np.zeros(len(rows), dtype=int), mf.item_factors[rows], target, 1
        )
        step_gap = np.append(vector - step_vector[0], bias - step_bias[0])
        gaps["als_step"].append(np.abs(step_gap).max())
        gaps["trained_vector"].append(np.abs(vector - trained).max())
        folded = sum(scorer.score_parts(vector, similarity).values())
        gaps["folded_score"].append(np.abs(folded - reference).max())
        same["folded_top"].append(_top(folded, rows) == _top(reference, rows))

        by_content = np.argsort(-similarity[unrated_rows], kind="stable")
        by_offline = np.argsort(-expected[offline_unrated], kind="stable")
        same["unrated_order"].append(np.array_equal(by_content, by_offline))
        expected[films.get_indexer(own["movie_id"])] = -np.inf
        crowded.append(bool(set(np.argsort(-expected)[:5]) & set(offline_unrated)))

    stranger = int(history["user_id"].max()) + 1
    nobody = offline.contributions(stranger).to_numpy().sum(axis=1)[offline_rated]
    no_picks = sum(scorer.score_parts(None, None).values())
    none = np.array([], dtype=int)
    return {
        "users": len(users),
        "rated_titles": rated,
        "same_parameters": {
            "max_score_difference": float(max(gaps["score"])),
            f"same_top_{TOP}": float(np.mean(same["top"])),
            "no_history_max_score_difference": float(np.abs(no_picks - nobody).max()),
            "no_history_same_order": _top(no_picks, none, rated) == _top(nobody, none, rated),
            "same_order_of_unrated_films": float(np.mean(same["unrated_order"])),
        },
        "fold_in": {
            "max_difference_from_als_user_step": float(max(gaps["als_step"])),
            "max_difference_from_trained_vector": float(max(gaps["trained_vector"])),
            "max_score_difference": float(max(gaps["folded_score"])),
            f"same_top_{TOP}": float(np.mean(same["folded_top"])),
        },
        "offline_top_5_with_an_unrated_film": float(np.mean(crowded)),
    }


def _top(scores: np.ndarray, seen: np.ndarray, k: int = TOP) -> list[int]:
    scores = scores.copy()
    scores[seen] = -np.inf
    return [int(row) for row in np.argsort(-scores, kind="stable")[:k] if np.isfinite(scores[row])]


def frozen(cutoff: str) -> str:
    components = pickle.loads((FITTED / f"components_{cutoff}.pkl").read_bytes())
    scorer = HybridScorer(load_artifact(ARTIFACTS / f"hybrid-{cutoff}"))
    history, _ = load_training_history(cutoff)
    liked = history.loc[history["rating"] >= components.popularity.min_rating, "user_id"].unique()
    users = np.random.default_rng(SEED).choice(np.sort(liked), NUM_USERS, replace=False)
    offline = make_hybrids(components)["Hybrid (fixed)"]
    result = compare_frozen(offline, scorer, history, [int(u) for u in users])
    result["model_version"] = scorer.artifact.manifest["model_version"]
    return _save(f"frozen_{cutoff}", result)


# --------------------------------------------------------------- 2. fold-in instead of refit
def fit_picks(name: str) -> str:
    """`refit`: pseudo-users in the training data. `without`: only the other users."""
    path = FITTED / f"picks_{name}.pkl"
    if path.exists():
        return f"{path.name} exists, not fitted again"
    data = make_picks_data()
    components = make_hybrid_components(
        film_vectors_by_movie_id(data.catalog), load_config("evaluation")["relevant_rating"]
    )
    components.fit(data.table if name == "refit" else _without_pseudo_users(data))
    write_atomically(path, lambda p: p.write_bytes(pickle.dumps(components)))
    return f"{path.name} saved"


def _without_pseudo_users(data: PicksData) -> pd.DataFrame:
    pseudo = set(data.pseudo_ids.values())
    return data.table[~data.table["user_id"].isin(pseudo)].reset_index(drop=True)


def picks() -> str:
    data = make_picks_data()
    refit: HybridComponents = pickle.loads((FITTED / "picks_refit.pkl").read_bytes())
    without: HybridComponents = pickle.loads((FITTED / "picks_without.pkl").read_bytes())
    offline = make_hybrids(refit)["Hybrid (fixed)"]
    artifact = build_artifact(
        without,
        _without_pseudo_users(data),
        data.catalog,
        title_vectors(data.catalog),
        load_config("evaluation")["validation_start"],
    )
    scorer = HybridScorer(artifact)
    titles = artifact.manifest["titles"]
    imdb = {t["movie_id"]: t["imdb_id"] for t in titles}
    movie = {t["imdb_id"]: t["movie_id"] for t in titles}
    rated_ids = np.array([t["movie_id"] for t in titles[: artifact.num_rated]])
    row_of = {m: row for row, m in enumerate(rated_ids)}
    chosen = data.table.groupby("user_id")["movie_id"].agg(list)

    result = {"users": len(data.users)}
    for n in PICKS:
        ndcg = {k: [] for k in ("refit", "fold_in", "bias_and_content", "content_only", "bias")}
        overlap, unpersonal = [], []
        for user in data.users:
            pseudo = data.pseudo_ids[user, n]
            movies = chosen[pseudo]
            full = [i.movie_id for i in offline.recommend(pseudo, len(titles))]
            served = scorer.recommend([imdb[m] for m in movies], k=len(titles))
            folded = [movie[r.title_id] for r in served.ranked]
            # Offline also ranks films without ratings; compare the lists on the same titles.
            full_rated = [m for m in full if m in row_of]
            overlap.append(len(set(full_rated[:5]) & set(folded[:5])) / 5)
            # How personal is the list? Compare with the one everybody gets (same titles hidden).
            everyone = scorer.recommend([], k=len(titles), hidden=[imdb[m] for m in movies])
            generic = {r.title_id for r in everyone.ranked[:5]}
            unpersonal.append(len(generic & {r.title_id for r in served.ranked[:5]}) / 5)
            similarity = scorer.similarity(np.sort([row_of[m] for m in movies]))
            scores = {
                "bias_and_content": sum(scorer.score_parts(None, similarity).values()),
                "bias": sum(scorer.score_parts(None, None).values()),
            }
            ndcg["refit"].append(data.ndcg(user, full))
            ndcg["fold_in"].append(data.ndcg(user, folded))
            content_model = refit.content.recommend(pseudo, len(titles))
            ndcg["content_only"].append(data.ndcg(user, [i.movie_id for i in content_model]))
            for name, values in scores.items():
                order = rated_ids[np.argsort(-values, kind="stable")]
                ndcg[name].append(data.ndcg(user, [int(m) for m in order]))
        fold_in = np.array(ndcg["fold_in"])
        result[f"{n} picks"] = {
            "ndcg_at_5": {name: float(np.mean(values)) for name, values in ndcg.items()},
            "fold_in_minus_refit": _paired(fold_in, np.array(ndcg["refit"])),
            "fold_in_minus_bias": _paired(fold_in, np.array(ndcg["bias"])),
            "bias_and_content_minus_content_only": _paired(
                np.array(ndcg["bias_and_content"]), np.array(ndcg["content_only"])
            ),
            "mean_top_5_overlap_with_refit": float(np.mean(overlap)),
            "mean_top_5_overlap_with_no_picks_list": float(np.mean(unpersonal)),
        }
    return _save("picks", result)


def _paired(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    gap = a - b
    return {
        "difference": float(gap.mean()),
        "standard_error": float(gap.std(ddof=1) / np.sqrt(len(gap))),
    }


def _save(name: str, result: dict) -> str:
    text = json.dumps(result, indent=2)
    write_atomically(FITTED / f"parity_{name}.json", lambda p: p.write_text(text + "\n"))
    return f"{name}: {text}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=15, help="minutes allowed per job")
    args = parser.parse_args()
    with ExperimentLock(LOCK_PATH):
        run_jobs(
            {f"frozen parameters {c}": (frozen, (c,)) for c in CUTOFFS}
            | {f"picks fit, {n}": (fit_picks, (n,)) for n in ("refit", "without")}
            | {"picks": (picks, ())},
            args.timeout,
        )


if __name__ == "__main__":
    main()
