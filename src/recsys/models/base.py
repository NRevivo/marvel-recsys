"""The one interface every model implements, so a single evaluator can measure them all."""

from dataclasses import dataclass
from typing import Protocol

import pandas as pd


@dataclass(frozen=True)
class ScoredItem:
    """One recommended film and the model's score for it (higher is better)."""

    movie_id: int
    score: float


class Recommender(Protocol):
    def fit(self, ratings: pd.DataFrame) -> None:
        """Learn from ratings with columns user_id, movie_id, rating, timestamp."""
        ...

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        """Return the top k films for the user, best first.

        Must never include a film the user rated in the data given to `fit`.
        """
        ...
