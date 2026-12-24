"""The onboarding case: how good is the list when a user has only picked a few films?

    uv run python scripts/evaluate_picks.py

New users in MovieLens have no picks, so onboarding is simulated with the T0 validation users:
1. All their ratings are removed from the training data, so no model knows them.
2. For each number of picks n, a pseudo-user is added whose only history is n films the real
   user liked, drawn at random, entered as 5-star ratings at the end of the training period.
3. Every model is fitted once on that table and ranks the T0 films for the pseudo-user. Films
   the real user had rated are removed from the list; the hits are what they liked afterwards.
All models get the same picks. Validation only.
"""

import argparse
from dataclasses import dataclass

import numpy as np
import pandas as pd

from recsys.compute import ExperimentLock, run_jobs
from recsys.evaluation.metrics import ndcg_at_k
from recsys.pipeline import (
    LOCK_PATH,
    build_models,
    load_config,
    load_ratings_and_catalog,
    release_dates_by_movie_id,
    validation_data,
)

PICKS = (1, 3, 5)
SEED = 42
MODELS = (
    "Popularity (liked count)",
    "Bias baseline",
    "Content-based",
    "MF NumPy (ALS)",
    "Hybrid (fixed)",
    "Hybrid (adaptive)",
    "Two-Tower",
)


def replace_by_picks(
    history: pd.DataFrame, users: list[int], pick_counts: tuple[int, ...], relevant_rating: float
) -> tuple[pd.DataFrame, dict[tuple[int, int], int]]:
    """History without `users`, plus one pseudo-user per (user, number of picks).

    Picks are nested: the 3 picks contain the 1 pick. Returns the table and the pseudo ids.
    """
    rng = np.random.default_rng(SEED)
    liked = history[history["rating"] >= relevant_rating].groupby("user_id")["movie_id"].agg(list)
    last, next_id = int(history["timestamp"].max()), int(history["user_id"].max()) + 1
    rows, pseudo_ids = [], {}
    for user in users:
        order = rng.permutation(sorted(liked[user]))
        for n in pick_counts:
            if len(order) < n:
                raise ValueError(f"User {user} liked fewer than {n} films")
            pseudo_ids[user, n] = next_id
            rows += [(next_id, int(film), 5.0, last) for film in order[:n]]
            next_id += 1
    picks = pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])
    kept = history.loc[~history["user_id"].isin(users), list(picks.columns)]
    return pd.concat([kept, picks], ignore_index=True), pseudo_ids


@dataclass(frozen=True)
class PicksData:
    """The simulated onboarding on the T0 validation users."""

    catalog: pd.DataFrame
    table: pd.DataFrame  # training ratings: the real users removed, their pseudo-users added
    pseudo_ids: dict[tuple[int, int], int]  # (real user, number of picks) -> pseudo-user
    users: list[int]
    candidates: set[int]
    rated: dict[int, set[int]]  # what the real user had rated: never counted in a list
    relevant: dict[int, set[int]]  # what they liked afterwards

    def ndcg(self, user: int, ranking: list[int]) -> float:
        allowed = [m for m in ranking if m in self.candidates and m not in self.rated[user]]
        return ndcg_at_k(allowed, self.relevant[user], 5)


def make_picks_data() -> PicksData:
    relevant_rating = load_config("evaluation")["relevant_rating"]
    ratings, catalog = load_ratings_and_catalog()
    data = validation_data(ratings, release_dates_by_movie_id(catalog), "window_start")
    candidates = set(data.candidate_movie_ids)
    history, target = data.history, data.target
    rated = history.groupby("user_id")["movie_id"].agg(set).to_dict()
    num_liked = history[history["rating"] >= relevant_rating].groupby("user_id").size()
    hits = target[(target["rating"] >= relevant_rating) & target["movie_id"].isin(candidates)]
    relevant = hits.groupby("user_id")["movie_id"].agg(set).to_dict()
    users = sorted(u for u in relevant if num_liked.get(u, 0) >= max(PICKS))
    table, pseudo_ids = replace_by_picks(history, users, PICKS, relevant_rating)
    return PicksData(catalog, table, pseudo_ids, users, candidates, rated, relevant)


def evaluate_picks() -> None:
    data = make_picks_data()
    catalog, users = data.catalog, data.users
    relevant_rating = load_config("evaluation")["relevant_rating"]
    print(f"{len(users)} of the T0 users liked at least {max(PICKS)} films before the cutoff")

    models, scores = build_models(catalog, relevant_rating), {}
    for name in MODELS:
        model = models[name]()
        model.fit(data.table)
        for n in PICKS:
            ndcg = []
            for user in users:
                top = model.recommend(data.pseudo_ids[user, n], len(catalog))
                ndcg.append(data.ndcg(user, [item.movie_id for item in top]))
            scores[name, n] = np.array(ndcg)
        print(f"{name}: done", flush=True)

    print("\nValidation NDCG@5 (difference from the Two-Tower, paired, ± standard error)")
    rows = {}
    for name in MODELS:
        rows[name] = {}
        for n in PICKS:
            gap = scores[name, n] - scores["Two-Tower", n]
            error = gap.std(ddof=1) / np.sqrt(len(gap))
            rows[name][f"{n} picks"] = (
                f"{scores[name, n].mean():.4f} ({gap.mean():+.4f} ± {error:.4f})"
            )
    print(pd.DataFrame(rows).T.to_string())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=20, help="minutes allowed")
    args = parser.parse_args()
    with ExperimentLock(LOCK_PATH):
        run_jobs({"picks": (evaluate_picks, ())}, args.timeout)


if __name__ == "__main__":
    main()
