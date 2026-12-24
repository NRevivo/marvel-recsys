"""One evaluator for every model.

The model is fit on `history` (the past) and asked for a ranked list for each user in
`target` (the future). A user counts if they have at least one rating in history and at
least one liked film in target. Users with no history are new users: they are the
onboarding case and are counted separately, not mixed into the main metric.

`evaluate` is the original protocol (top-k over whatever the model ranks).
`evaluate_scenarios` asks each model ONCE per user for its full ranking and derives:
- full:  the original protocol, unchanged.
- warm:  candidates and relevant films restricted to films with >= 1 rating in history.
- cold:  films with no rating in history. Two views: how many liked cold films reach the
         full top-k (cold recall), and a cold-only ranking for models that rank cold films.
Every model sees the same candidate set and the same eligibility rules per scenario.
`evaluate_rating_prediction` gives RMSE and MAE for models that predict ratings.
"""

import time
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import pandas as pd

from recsys.evaluation.metrics import mae, ndcg_at_k, precision_at_k, recall_at_k, rmse
from recsys.models.base import Recommender


@dataclass(frozen=True)
class EvaluationResult:
    metrics: dict[str, float]  # e.g. {"ndcg@5": 0.31, "precision@5": 0.22, ...}
    num_users_evaluated: int
    num_new_users_skipped: int
    num_users_without_liked_film: int


def evaluate(
    model: Recommender,
    history: pd.DataFrame,
    target: pd.DataFrame,
    ks: list[int],
    relevant_rating: float,
) -> EvaluationResult:
    """Fit `model` on `history` and measure its top-k lists against `target`."""
    model.fit(history)
    seen_by_user = history.groupby("user_id")["movie_id"].agg(set).to_dict()
    liked_by_user = (
        target[target["rating"] >= relevant_rating]
        .groupby("user_id")["movie_id"]
        .agg(set)
        .to_dict()
    )

    target_users = set(target["user_id"])
    new_users = target_users - set(seen_by_user)
    users_to_evaluate = sorted(set(liked_by_user) - new_users)

    max_k = max(ks)
    scores: dict[str, list[float]] = {name: [] for name in _metric_names(ks)}
    for user_id in users_to_evaluate:
        recommended = [item.movie_id for item in model.recommend(user_id, max_k)]
        _check_no_seen_films(user_id, recommended, seen_by_user[user_id])
        relevant = liked_by_user[user_id]
        for k in ks:
            scores[f"ndcg@{k}"].append(ndcg_at_k(recommended, relevant, k))
            scores[f"precision@{k}"].append(precision_at_k(recommended, relevant, k))
            scores[f"recall@{k}"].append(recall_at_k(recommended, relevant, k))

    return EvaluationResult(
        metrics={name: sum(values) / len(values) for name, values in scores.items()},
        num_users_evaluated=len(users_to_evaluate),
        num_new_users_skipped=len(new_users),
        num_users_without_liked_film=len(target_users - new_users - set(liked_by_user)),
    )


def _metric_names(ks: list[int]) -> list[str]:
    return [f"{metric}@{k}" for k in ks for metric in ("ndcg", "precision", "recall")]


def _check_no_seen_films(user_id: int, recommended: list[int], seen: set[int]) -> None:
    # A model that recommends what the user already rated would look better than it is.
    repeated = seen.intersection(recommended)
    if repeated:
        raise AssertionError(f"Model recommended films user {user_id} already rated: {repeated}")


@dataclass(frozen=True)
class ScenarioResult:
    """Ranking metrics for one scenario (full, warm, cold_only or cold_in_full)."""

    metrics: dict[str, float]  # NaN when the model ranks no candidate (not rankable)
    num_users: int  # eligible users: history + >= 1 liked candidate film in target
    num_candidates: int  # films in the scenario's candidate set (before removing seen films)
    num_relevant: int  # liked (user, film) pairs among candidates, over eligible users
    num_hits: dict[int, int]  # relevant films in the top k, summed over users
    coverage: dict[int, float]  # distinct films in any top-k list / num_candidates
    per_user_ndcg: np.ndarray  # NDCG at the first k, per eligible user (sorted by user id)
    rankable: bool  # False: the model put no candidate film in any list


@dataclass(frozen=True)
class ScenarioReport:
    full: ScenarioResult
    warm: ScenarioResult
    cold_only: ScenarioResult
    cold_in_full: ScenarioResult  # recall of liked cold films inside the full top-k lists
    # Per user, for analysis: the first max(ks) films shown and the films they liked.
    top_lists: dict[int, tuple[list[int], set[int]]]
    num_new_users_skipped: int
    fit_seconds: float
    recommend_ms_per_user: float


def evaluate_scenarios(
    model: Recommender,
    history: pd.DataFrame,
    target: pd.DataFrame,
    candidate_movie_ids: set[int],
    ks: list[int],
    relevant_rating: float,
    unavailable_movie_ids: frozenset[int] = frozenset(),
) -> ScenarioReport:
    """Fit once, rank every candidate once per user, score the three scenarios.

    `candidate_movie_ids`: every film that may be recommended (the MovieLens films of the
    catalog that are available in this window). Warm = candidates with a rating in
    `history`; cold = the rest.

    `unavailable_movie_ids`: films not released in this window (evaluation/protocol.py).
    Models do not know release dates, so the evaluator removes these films from every
    model's ranking (the same filter for all models, like a candidate generation step) and
    then checks that nothing outside the candidates is left. Liked films are restricted to
    the candidates, so unavailable films are never relevant, never in IDCG, and never in
    the coverage denominator.
    """
    start = time.perf_counter()
    model.fit(history)
    fit_seconds = time.perf_counter() - start

    seen_by_user = history.groupby("user_id")["movie_id"].agg(set).to_dict()
    warm = candidate_movie_ids & set(history["movie_id"])
    cold = candidate_movie_ids - warm
    liked = target[
        (target["rating"] >= relevant_rating) & target["movie_id"].isin(candidate_movie_ids)
    ]
    liked_by_user = liked.groupby("user_id")["movie_id"].agg(set).to_dict()
    new_users = set(target["user_id"]) - set(seen_by_user)
    users = sorted(u for u in liked_by_user if u in seen_by_user)

    rankings: dict[int, list[int]] = {}
    start = time.perf_counter()
    for user_id in users:
        ranking = available_ranking(model, user_id, candidate_movie_ids, unavailable_movie_ids)
        _check_no_seen_films(user_id, ranking, seen_by_user[user_id])
        rankings[user_id] = ranking
    recommend_ms = 1000 * (time.perf_counter() - start) / max(len(users), 1)

    def restricted(candidates: set[int]) -> ScenarioResult:
        lists = {u: [m for m in rankings[u] if m in candidates] for u in users}
        relevant = {u: liked_by_user[u] & candidates for u in users}
        return _score(lists, relevant, len(candidates), ks)

    full = _score(rankings, {u: liked_by_user[u] for u in users}, len(candidate_movie_ids), ks)
    cold_relevant = {u: liked_by_user[u] & cold for u in users}
    cold_in_full = _score(rankings, cold_relevant, len(cold), ks)
    return ScenarioReport(
        full=full,
        warm=restricted(warm),
        cold_only=restricted(cold),
        cold_in_full=cold_in_full,
        top_lists={u: (rankings[u][: max(ks)], liked_by_user[u]) for u in users},
        num_new_users_skipped=len(new_users),
        fit_seconds=fit_seconds,
        recommend_ms_per_user=recommend_ms,
    )


def available_ranking(
    model: Recommender,
    user_id: int,
    candidate_movie_ids: set[int],
    unavailable_movie_ids: frozenset[int] = frozenset(),
) -> list[int]:
    """The model's ranking for one user with unavailable (not yet released) films removed.

    Asks for enough films that removing the unavailable ones still leaves every candidate.
    Fails if a film outside the candidates is left: a model must never put a future title,
    or any title outside the catalog window, in front of a user.
    """
    request = len(candidate_movie_ids) + len(unavailable_movie_ids)
    ranking = [
        item.movie_id
        for item in model.recommend(user_id, request)
        if item.movie_id not in unavailable_movie_ids
    ][: len(candidate_movie_ids)]
    outside = set(ranking) - set(candidate_movie_ids)
    if outside:
        raise AssertionError(f"Model recommended films outside the candidates: {outside}")
    return ranking


def _score(
    lists: dict[int, list[int]], relevant: dict[int, set[int]], num_candidates: int, ks: list[int]
) -> ScenarioResult:
    """Average the metrics over users with >= 1 relevant film in this scenario."""
    users = sorted(u for u in lists if relevant[u])
    scores: dict[str, list[float]] = {name: [] for name in _metric_names(ks)}
    hits = dict.fromkeys(ks, 0)
    shown: dict[int, set[int]] = {k: set() for k in ks}
    for user_id in users:
        recommended, liked = lists[user_id], relevant[user_id]
        for k in ks:
            scores[f"ndcg@{k}"].append(ndcg_at_k(recommended, liked, k))
            scores[f"precision@{k}"].append(precision_at_k(recommended, liked, k))
            scores[f"recall@{k}"].append(recall_at_k(recommended, liked, k))
            hits[k] += sum(1 for m in recommended[:k] if m in liked)
            shown[k].update(recommended[:k])
    rankable = any(lists[u] for u in users)
    metrics = {
        name: (float(np.mean(values)) if users and rankable else float("nan"))
        for name, values in scores.items()
    }
    return ScenarioResult(
        metrics=metrics,
        num_users=len(users),
        num_candidates=num_candidates,
        num_relevant=sum(len(relevant[u]) for u in users),
        num_hits=hits,
        coverage={k: len(shown[k]) / num_candidates if num_candidates else 0.0 for k in ks},
        per_user_ndcg=np.array(scores[f"ndcg@{ks[0]}"]),
        rankable=rankable,
    )


class RatingPredictor(Protocol):
    """A model that predicts a rating (Bias, MF), not only a ranking."""

    def fit(self, ratings: pd.DataFrame) -> None: ...

    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray: ...


@dataclass(frozen=True)
class RatingResult:
    rmse: float
    mae: float
    num_ratings: int
    num_ratings_of_new_films: int  # film had no rating in history: predicted without its bias


def evaluate_rating_prediction(
    model: RatingPredictor,
    history: pd.DataFrame,
    target: pd.DataFrame,
    rating_min: float = 0.5,
    rating_max: float = 5.0,
) -> RatingResult:
    """Fit on `history`, then RMSE and MAE over every `target` rating of users with history.

    Same users as the ranking metrics minus the "has a liked film" rule: a low rating is a
    rating to predict too. New users are left out, as in `evaluate`. Predictions are clipped
    to the rating scale (MovieLens: 0.5 to 5.0): a prediction of 5.4 cannot be right, and
    clipping it is free accuracy every model gets in the same way.
    """
    model.fit(history)
    known = target[target["user_id"].isin(set(history["user_id"]))]
    predicted = np.clip(model.predict(known["user_id"], known["movie_id"]), rating_min, rating_max)
    actual = known["rating"].to_numpy()
    return RatingResult(
        rmse=rmse(predicted, actual),
        mae=mae(predicted, actual),
        num_ratings=len(known),
        num_ratings_of_new_films=int((~known["movie_id"].isin(set(history["movie_id"]))).sum()),
    )
