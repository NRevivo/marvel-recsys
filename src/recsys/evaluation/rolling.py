"""Rolling temporal evaluation: refit every month, recommend on the day the user shows up.

T0 and T1 freeze the models for a whole year. In a real service models are refit regularly and
new films enter the list on their release day. This module replays that:

1. The window is cut into monthly steps. At the start of each step the models are refit on
   every rating given before it (`history`), never on anything later.
2. Inside a step, a REQUEST is one user on one day: the day they rated something. The list is
   built from films released on or before that day. A film released on the 15th is not eligible
   on the 14th and is eligible on the 15th, although the models last saw data on the 1st: for
   them it is a true cold film (0 ratings).
3. Films the user rated before that day, inside the step too, are removed from the list: they
   are that user's past. They are used for nothing else.
4. Relevant = the films the user rated >= 4 on that day. A request counts if the user is known
   (passed the activity rule on the history) and liked at least one eligible film.

Reported per request: NDCG, recall, and recall split by how many ratings the liked film had at
the last refit. One user can have several requests, so they are not independent: standard
errors are computed per user (clustered), not per request.

Assumptions: the rating day is the recommendation day (people often rate long after watching,
so "eligible that day" is right but "wanted that day" is a guess), and refitting is monthly.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from recsys.data.ratings import filter_until_stable
from recsys.evaluation.metrics import ndcg_at_k, precision_at_k, recall_at_k
from recsys.evaluation.protocol import drop_pre_release_ratings
from recsys.models.base import Recommender


@dataclass(frozen=True)
class Request:
    user_id: int
    day: pd.Timestamp
    liked: frozenset[int]  # eligible films rated >= relevant_rating that day
    rated_earlier_in_step: frozenset[int]


@dataclass(frozen=True)
class RollingStep:
    start: pd.Timestamp
    history: pd.DataFrame  # ratings before `start`, activity rules applied
    requests: list[Request]
    unknown_user_requests: list[Request]  # no usable history: reported apart (new users)


def make_rolling_steps(
    ratings: pd.DataFrame,
    release_dates: pd.Series,
    start: str,
    end: str,
    min_user_ratings: int,
    min_movie_ratings: int,
    relevant_rating: float,
    step_months: int = 1,
    only: int | None = None,
) -> list[RollingStep]:
    """Histories and requests for every step of [start, end), or for step number `only`."""
    ratings, _ = drop_pre_release_ratings(ratings, release_dates)
    rated_at = pd.to_datetime(ratings["timestamp"], unit="s")
    edges = pd.date_range(start, end, freq=pd.DateOffset(months=step_months))
    if edges[-1] != pd.Timestamp(end):
        raise ValueError("The window must be a whole number of steps")
    steps = []
    limits = list(zip(edges[:-1], edges[1:], strict=True))
    for step_start, step_end in limits if only is None else [limits[only]]:
        history, _ = filter_until_stable(
            ratings[rated_at < step_start], min_user_ratings, min_movie_ratings
        )
        inside = (rated_at >= step_start) & (rated_at < step_end)
        requests, unknown = _requests(
            ratings[inside].assign(day=rated_at[inside].dt.normalize()),
            set(history["user_id"]),
            relevant_rating,
        )
        steps.append(RollingStep(step_start, history, requests, unknown))
    return steps


def _requests(
    ratings: pd.DataFrame, known_users: set[int], relevant_rating: float
) -> tuple[list[Request], list[Request]]:
    requests, unknown = [], []
    for user_id, user_ratings in ratings.groupby("user_id"):
        earlier: set[int] = set()
        for day, day_ratings in user_ratings.groupby("day"):
            liked = day_ratings.loc[day_ratings["rating"] >= relevant_rating, "movie_id"]
            liked = frozenset(int(m) for m in liked) - earlier
            if liked:
                request = Request(int(user_id), day, liked, frozenset(earlier))
                (requests if user_id in known_users else unknown).append(request)
            earlier |= {int(m) for m in day_ratings["movie_id"]}
    return requests, unknown


def eligible_ranking(ranking: list[int], request: Request, release_dates: pd.Series) -> list[int]:
    """The ranking without films unreleased on the request day or already rated by then."""
    return [
        m
        for m in ranking
        if release_dates[m] <= request.day and m not in request.rated_earlier_in_step
    ]


def evaluate_step(
    model: Recommender,
    step: RollingStep,
    release_dates: pd.Series,
    ks: list[int],
    count_buckets: list[int],
) -> pd.DataFrame:
    """One row per request: metrics, and liked films / hits@k[0] per item-count bucket.

    `model` must already be fitted on `step.history`.
    """
    seen_by_user = step.history.groupby("user_id")["movie_id"].agg(set).to_dict()
    counts = step.history.groupby("movie_id").size().to_dict()
    dates = release_dates.to_dict()
    num_films = len(release_dates)
    rankings: dict[int, list[int]] = {}
    rows = []
    for request in step.requests:
        user_id = request.user_id
        if user_id not in rankings:
            rankings[user_id] = [i.movie_id for i in model.recommend(user_id, num_films)]
            repeated = seen_by_user[user_id].intersection(rankings[user_id])
            if repeated:
                raise AssertionError(f"Model recommended films user {user_id} rated: {repeated}")
        ranking = eligible_ranking(rankings[user_id], request, dates)
        row = {"user_id": user_id, "day": request.day, "top": tuple(ranking[: ks[0]])}
        for k in ks:
            row[f"ndcg@{k}"] = ndcg_at_k(ranking, request.liked, k)
            row[f"precision@{k}"] = precision_at_k(ranking, request.liked, k)
            row[f"recall@{k}"] = recall_at_k(ranking, request.liked, k)
        top = set(ranking[: ks[0]])
        for bucket in range(len(count_buckets) + 1):
            row[f"liked_{bucket}"] = row[f"hits_{bucket}"] = 0
        for movie_id in request.liked:
            bucket = int(np.searchsorted(count_buckets, counts.get(movie_id, 0), side="right"))
            row[f"liked_{bucket}"] += 1
            row[f"hits_{bucket}"] += movie_id in top
        rows.append(row)
    return pd.DataFrame(rows)


def bucket_labels(count_buckets: list[int]) -> list[str]:
    """[1, 50, 500] -> ["0", "1-49", "50-499", "500+"]."""
    edges = [0, *count_buckets]
    labels = [
        str(low) if high - low == 1 else f"{low}-{high - 1}"
        for low, high in zip(edges[:-1], edges[1:], strict=True)
    ]
    return [*labels, f"{edges[-1]}+"]


def summarize(rows: pd.DataFrame, ks: list[int], count_buckets: list[int]) -> dict[str, float]:
    """Mean metrics over requests, and recall@k[0] per bucket (hits / liked, pooled)."""
    summary = {
        f"{metric}@{k}": float(rows[f"{metric}@{k}"].mean())
        for k in ks
        for metric in ("ndcg", "precision", "recall")
    }
    for bucket, label in enumerate(bucket_labels(count_buckets)):
        liked = rows[f"liked_{bucket}"].sum()
        summary[f"recall@{ks[0]} [{label}]"] = (
            float(rows[f"hits_{bucket}"].sum() / liked) if liked else float("nan")
        )
    return summary


def clustered_difference(a: np.ndarray, b: np.ndarray, user_ids: np.ndarray) -> tuple[float, float]:
    """Mean of a - b over requests, with a standard error clustered by user.

    SE² = G/(G−1) · Σ_users (Σ_requests of the user (d − mean d))² / N². With one request per
    user it is the usual paired standard error.
    """
    difference = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    mean = float(difference.mean())
    _, groups = np.unique(user_ids, return_inverse=True)
    sums = np.bincount(groups, weights=difference - mean)
    correction = len(sums) / (len(sums) - 1)
    return mean, float(np.sqrt(correction * (sums**2).sum()) / len(difference))


def clustered_bootstrap(
    numerator: np.ndarray,
    denominator: np.ndarray,
    user_ids: np.ndarray,
    resamples: int = 10_000,
    confidence: float = 0.95,
    seed: int = 42,
) -> tuple[float, float]:
    """Percentile bootstrap interval of sum(numerator) / sum(denominator), over whole users.

    Every resample draws as many users as there are, with replacement, and takes all requests of
    each drawn user, so requests of one user stay together. For a paired comparison of two models
    the numerator is their difference on each request:
        NDCG:   a - b                over 1
        recall: hits of a - hits of b over the number of liked films
    """
    _, groups = np.unique(user_ids, return_inverse=True)
    top = np.bincount(groups, weights=np.asarray(numerator, dtype=float))
    bottom = np.bincount(groups, weights=np.asarray(denominator, dtype=float))
    if bottom.sum() == 0:
        return float("nan"), float("nan")
    rng, num_users, ratios = np.random.default_rng(seed), len(top), []
    for size in _chunks(resamples, 500):  # 500 at a time keeps memory small
        drawn = rng.integers(num_users, size=(size, num_users))
        with np.errstate(invalid="ignore", divide="ignore"):
            ratios.append(top[drawn].sum(axis=1) / bottom[drawn].sum(axis=1))
    tail = 100 * (1 - confidence) / 2
    low, high = np.nanpercentile(np.concatenate(ratios), [tail, 100 - tail])
    return float(low), float(high)


def _chunks(total: int, size: int) -> list[int]:
    return [min(size, total - done) for done in range(0, total, size)]
