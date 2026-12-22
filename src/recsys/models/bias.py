"""Bias baseline: predicted rating = global mean + user bias + film bias.

    r̂_ui = μ + b_u + b_i

μ is the mean rating in the training data. b_i says how much film i is rated above or below
μ; b_u says how much more generous than average user u is. Both are regularized: a film with
3 ratings gets a bias pulled toward 0, a film with 10,000 ratings keeps its own average.

The biases are meant to minimize the regularized squared error (μ fixed to the mean):

    J(b) = Σ_(u,i) (r_ui − μ − b_u − b_i)²  +  λ_item Σ_i b_i²  +  λ_user Σ_u b_u²

Setting ∂J/∂b_i = 0 with the user biases held fixed gives
    b_i = Σ_u (r_ui − μ − b_u) / (λ_item + |U_i|)          U_i = users who rated i
and ∂J/∂b_u = 0 with the film biases held fixed gives
    b_u = Σ_i (r_ui − μ − b_i) / (λ_user + |I_u|)          I_u = films u rated

Two estimation methods:
- "one_pass" (default): film biases with b_u = 0, then user biases once. This is the first
  sweep of the method below, so it is an APPROXIMATION of the joint minimum: film biases
  absorb some user generosity (a film watched mostly by generous users looks better).
- "alternating": repeat both updates until no bias moves more than `tolerance` (or
  `max_iterations`). Each update minimizes J exactly in one block of variables, so J never
  goes up; J is a convex quadratic, so this converges to the joint minimum.

Unseen users and films: a user or film with no training rating has no evidence, so its bias
is 0. A new film is predicted at μ + b_u; a new user at μ + b_i.

Ranking: for one user, b_u is added to every film, so it never changes the order of a fixed
set of candidate films. The ranking is the order of b_i ("best rated per rating"), the same
for every user apart from the films they already rated.
"""

import numpy as np
import pandas as pd

from recsys.models.base import ScoredItem

METHODS = ("one_pass", "alternating")


class BiasBaseline:
    def __init__(
        self,
        item_reg: float = 10.0,
        user_reg: float = 10.0,
        method: str = "one_pass",
        max_iterations: int = 50,
        tolerance: float = 1e-6,
    ) -> None:
        if method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}, got {method!r}")
        self.item_reg = item_reg
        self.user_reg = user_reg
        self.method = method
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.global_mean = 0.0
        self.item_bias: pd.Series = pd.Series(dtype=float)
        self.user_bias: pd.Series = pd.Series(dtype=float)
        self.num_iterations = 0
        self._ranked_movie_ids: list[int] = []
        self._seen_by_user: dict[int, set[int]] = {}

    def fit(self, ratings: pd.DataFrame) -> None:
        self.global_mean = float(ratings["rating"].mean())
        centered = ratings["rating"].astype(float) - self.global_mean
        user_ids, movie_ids = ratings["user_id"], ratings["movie_id"]

        user_bias_per_row = pd.Series(0.0, index=ratings.index)
        sweeps = 1 if self.method == "one_pass" else self.max_iterations
        for sweep in range(1, sweeps + 1):
            item_bias = _regularized_mean(centered - user_bias_per_row, movie_ids, self.item_reg)
            item_bias_per_row = movie_ids.map(item_bias)
            user_bias = _regularized_mean(centered - item_bias_per_row, user_ids, self.user_reg)
            new_user_bias_per_row = user_ids.map(user_bias)

            # Converged when no rating's user part moved more than the tolerance.
            change = float((new_user_bias_per_row - user_bias_per_row).abs().max())
            user_bias_per_row = new_user_bias_per_row
            self.num_iterations = sweep
            if self.method == "alternating" and change < self.tolerance:
                break

        self.item_bias, self.user_bias = item_bias, user_bias
        ranked = self.item_bias.reset_index(name="bias").sort_values(
            ["bias", "movie_id"], ascending=[False, True]
        )
        self._ranked_movie_ids = ranked["movie_id"].tolist()
        self._seen_by_user = ratings.groupby("user_id")["movie_id"].agg(set).to_dict()

    def objective(self, ratings: pd.DataFrame) -> float:
        """J(b) on `ratings`: squared error plus both penalties (to check convergence)."""
        error = ratings["rating"].to_numpy(dtype=float) - self.predict(
            ratings["user_id"], ratings["movie_id"]
        )
        return float(
            (error**2).sum()
            + self.item_reg * (self.item_bias**2).sum()
            + self.user_reg * (self.user_bias**2).sum()
        )

    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        """Predicted rating for each (user, film) pair; unseen user or film -> bias 0.

        Not clipped: the evaluator clips to the rating scale for RMSE, and ranking uses the
        raw score.
        """
        user_bias = user_ids.map(self.user_bias).fillna(0.0).to_numpy()
        item_bias = movie_ids.map(self.item_bias).fillna(0.0).to_numpy()
        return self.global_mean + user_bias + item_bias

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        """Top k unseen films with a training rating, by b_i (ties: lower movie_id first).

        Films with no training rating are not ranked: their score would be μ + b_u for all
        of them, a tie that carries no information about the film.
        """
        seen = self._seen_by_user.get(user_id, set())
        user_bias = float(self.user_bias.get(user_id, 0.0))
        top = []
        for movie_id in self._ranked_movie_ids:
            if movie_id in seen:
                continue
            score = self.global_mean + user_bias + float(self.item_bias[movie_id])
            top.append(ScoredItem(movie_id=movie_id, score=score))
            if len(top) == k:
                break
        return top


def _regularized_mean(values: pd.Series, groups: pd.Series, reg: float) -> pd.Series:
    """Σ values / (reg + count) per group: the ridge estimate of a per-group offset."""
    grouped = values.groupby(groups)
    return grouped.sum() / (reg + grouped.size())
