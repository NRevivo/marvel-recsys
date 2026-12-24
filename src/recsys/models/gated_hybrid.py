"""Gated hybrid: the fixed hybrid and the Two-Tower model, mixed by a gate (experiment).

    P(u, i) = (1 - g) · P_hybrid(u, i) + g · P_two_tower(u, i)
    g(u, i) = g_max · trust(n_u, c_u) · trust(n_i, c_i)

n_u = ratings of the user, n_i = ratings of the film, both at training time. The idea: the
Two-Tower is trusted more the more it knows about the user and about the film.

    trust(n, c) = 0            if n = 0
                  n / (n + c)  otherwise

Edge cases, all following from this definition:
- c = 0 switches a count off: trust is 1 for every n > 0. The formula n / (n + c) alone would be
  0/0 at n = c = 0; 0 is its limit as c goes to 0, so nothing jumps when c is made small.
- n_i = 0, a new film: g = 0 for any c. The fixed hybrid decides alone, because its curve for new
  films is its strength and the Two-Tower's weakness.
- n_u = 0, an unknown user: g = 0 for any c, so the hybrid's own fallback answers.
- g_max = 0 is exactly the fixed hybrid.

The Two-Tower's scores are made comparable the same way as the hybrid's parts: z-scores per user
over films with ratings, then one Platt curve (models/calibration.py). Without it a gate that
differs between films would reorder them only because the two models use different scales.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from recsys.models.base import ScoredItem
from recsys.models.calibration import PlattCalibrator
from recsys.models.hybrid import HybridRecommender, z_scores
from recsys.models.two_tower import TwoTowerRecommender


@dataclass(frozen=True)
class Gate:
    g_max: float
    c_u: float = 0.0
    c_i: float = 0.0

    def __post_init__(self) -> None:
        if not 0 <= self.g_max <= 1:
            raise ValueError("g_max must be in [0, 1]")
        if self.c_u < 0 or self.c_i < 0:
            raise ValueError("c_u and c_i must be >= 0")

    @property
    def form(self) -> str:
        if self.g_max == 0:
            return "fixed"
        return {(0, 0): "constant", (1, 0): "user", (0, 1): "item", (1, 1): "both"}[
            int(self.c_u > 0), int(self.c_i > 0)
        ]

    def __call__(self, user_counts: np.ndarray, item_counts: np.ndarray) -> np.ndarray:
        """g for every pair; the two arrays are broadcast against each other."""
        return self.g_max * trust(user_counts, self.c_u) * trust(item_counts, self.c_i)


def trust(count: np.ndarray, c: float) -> np.ndarray:
    count = np.asarray(count, dtype=float)
    known = count > 0
    # Where count is 0 the denominator becomes c + 1, so there is no division by zero.
    return np.where(known, count / (count + c + ~known), 0.0)


def gated_scores(
    hybrid: np.ndarray,
    two_tower_z: np.ndarray,
    user_counts: np.ndarray,
    item_counts: np.ndarray,
    curve: PlattCalibrator,
    gate: Gate,
) -> np.ndarray:
    """The formula of the module docstring, for one user or for requests x films at once."""
    g = gate(user_counts, item_counts)
    return (1 - g) * hybrid + g * curve(two_tower_z)


class GatedHybrid:
    def __init__(
        self,
        hybrid: HybridRecommender,
        two_tower: TwoTowerRecommender,
        curve: PlattCalibrator,
        gate: Gate,
    ) -> None:
        self.hybrid, self.two_tower, self.curve, self.gate = hybrid, two_tower, curve, gate

    def fit(self, ratings: pd.DataFrame) -> None:
        self.hybrid.fit(ratings)
        self.two_tower.fit(ratings)
        if not np.array_equal(self.hybrid.components.movie_ids, self.two_tower.movie_ids):
            raise ValueError("The hybrid and the Two-Tower must score the same films")

    def scores(self, user_id: int) -> np.ndarray:
        """Score of every film, in the order of `hybrid.components.movie_ids`."""
        components = self.hybrid.components
        return gated_scores(
            self.hybrid.contributions(user_id).to_numpy().sum(axis=1),
            z_scores(self.two_tower.scores(user_id), components.item_counts > 0),
            np.array(components.user_counts.get(user_id, 0)),
            components.item_counts,
            self.curve,
            self.gate,
        )

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        """Top k unseen films (ties: lower movie_id first)."""
        components, scores = self.hybrid.components, self.scores(user_id)
        scores[components.seen_rows(user_id)] = -np.inf
        order = np.argsort(-scores, kind="stable")[:k]  # movie_ids are sorted
        return [
            ScoredItem(movie_id=int(components.movie_ids[row]), score=float(scores[row]))
            for row in order
            if np.isfinite(scores[row])
        ]
