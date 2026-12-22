"""Calibrate and tune the hybrid on past recommendations, without the validation set.

For every rolling request in the tuning window (evaluation/rolling.py) we keep each component's
normalized score of every film, which films were eligible, and which were liked. On these
arrays a calibration curve is a small logistic regression, and trying a blend is only
arithmetic, because no model has to be refit.
"""

from dataclasses import dataclass, fields

import numpy as np
import pandas as pd

from recsys.evaluation.rolling import RollingStep
from recsys.models.calibration import PlattCalibrator, fit_platt
from recsys.models.hybrid import HybridComponents, HybridWeights, blend


@dataclass(frozen=True)
class RequestScores:
    """R requests x F films (sorted by movie_id)."""

    mf: np.ndarray  # z-scores; NaN for films without ratings
    bias: np.ndarray
    content: np.ndarray  # whole row NaN for users with no liked film
    popularity: np.ndarray
    eligible: np.ndarray  # released, and not rated by the user before
    liked: np.ndarray
    item_counts: np.ndarray
    user_counts: np.ndarray  # R x 1
    user_ids: np.ndarray  # R

    @staticmethod
    def concatenate(parts: list["RequestScores"]) -> "RequestScores":
        return RequestScores(
            **{f.name: np.concatenate([getattr(p, f.name) for p in parts])
               for f in fields(RequestScores)}
        )  # fmt: skip


def score_requests(
    components: HybridComponents, step: RollingStep, release_dates: pd.Series
) -> RequestScores:
    """`components` must be fitted on `step.history`."""
    films = components.movie_ids
    released_on = release_dates.loc[films].to_numpy()
    row_of = {int(m): row for row, m in enumerate(films)}
    num_films = len(films)
    rows = {f.name: [] for f in fields(RequestScores)}
    for request in step.requests:
        z = components.normalized_scores(request.user_id)
        eligible = released_on <= np.datetime64(request.day)
        eligible[components.seen_rows(request.user_id)] = False
        eligible[[row_of[m] for m in request.rated_earlier_in_step]] = False
        liked = np.zeros(num_films, dtype=bool)
        liked[[row_of[m] for m in request.liked]] = True
        rows["mf"].append(z["mf"])
        rows["bias"].append(z["bias"])
        rows["content"].append(np.full(num_films, np.nan) if z["content"] is None else z["content"])
        rows["popularity"].append(z["popularity"])
        rows["eligible"].append(eligible)
        rows["liked"].append(liked)
        rows["item_counts"].append(components.item_counts)
        rows["user_counts"].append([components.user_counts[request.user_id]])
        rows["user_ids"].append(request.user_id)
    return RequestScores(**{name: np.array(values) for name, values in rows.items()})


def fit_calibrators(scores: RequestScores) -> dict[str, PlattCalibrator]:
    """One curve per component on eligible films with ratings, one for content on new films."""
    has_profile = ~np.isnan(scores.content)
    rated = scores.eligible & (scores.item_counts > 0)
    new = scores.eligible & (scores.item_counts == 0)
    examples = {
        "mf": (scores.mf, rated),
        "bias": (scores.bias, rated),
        "content": (scores.content, rated & has_profile),
        "popularity": (scores.popularity, rated),
        "content_new": (scores.content, new & has_profile),
    }
    return {name: fit_platt(z[mask], scores.liked[mask]) for name, (z, mask) in examples.items()}


def blended_scores(
    scores: RequestScores, calibrators: dict[str, PlattCalibrator], weights: HybridWeights
) -> np.ndarray:
    """Hybrid score of every request x film (the same `blend` the recommender uses)."""
    total = np.empty(scores.mf.shape)
    has_profile = ~np.isnan(scores.content[:, 0])
    for group, content in ((has_profile, scores.content), (~has_profile, None)):
        if group.any():
            z = {
                "mf": scores.mf[group],
                "bias": scores.bias[group],
                "content": None if content is None else content[group],
                "popularity": scores.popularity[group],
            }
            parts = blend(
                z, scores.item_counts[group], scores.user_counts[group], calibrators, weights
            )
            total[group] = sum(parts.values())
    return total


def ndcg_per_request(total: np.ndarray, scores: RequestScores, k: int) -> np.ndarray:
    """NDCG@k of every request at once; same tie rule as the recommender (lower movie_id)."""
    order = np.argsort(-np.where(scores.eligible, total, -np.inf), axis=1, kind="stable")[:, :k]
    hits = np.take_along_axis(scores.liked, order, axis=1)
    discounts = 1.0 / np.log2(np.arange(2, k + 2))
    ideal = np.cumsum(discounts)[np.minimum(scores.liked.sum(axis=1), k) - 1]
    return hits @ discounts / ideal
