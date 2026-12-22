"""Popularity baseline: recommend the most liked films the user has not rated yet.

Everyone gets the same order, so this model knows nothing about the user except what they
already rated. Every other model has to beat it to justify its complexity.
"""

import pandas as pd

from recsys.models.base import ScoredItem


class PopularityRecommender:
    """Score = number of ratings >= `min_rating` a film got in the training data.

    With `min_rating=None` every rating counts, so a film that many people rated and
    disliked still ranks high. Counting only liked ratings is the fairer default.
    """

    def __init__(self, min_rating: float | None = 4.0) -> None:
        self.min_rating = min_rating
        self._ranked_movie_ids: list[int] = []
        self._scores: dict[int, float] = {}
        self._seen_by_user: dict[int, set[int]] = {}

    def fit(self, ratings: pd.DataFrame) -> None:
        counted = (
            ratings if self.min_rating is None else ratings[ratings["rating"] >= self.min_rating]
        )
        counts = counted.groupby("movie_id").size()
        # Films rated but never liked still get a score of 0, so they can be recommended last.
        counts = counts.reindex(ratings["movie_id"].unique(), fill_value=0)
        # Ties broken by movie id so results do not depend on row order.
        ranked = counts.reset_index(name="count").sort_values(
            ["count", "movie_id"], ascending=[False, True]
        )
        self._ranked_movie_ids = ranked["movie_id"].tolist()
        self._scores = dict(zip(ranked["movie_id"], ranked["count"].astype(float), strict=True))
        self._seen_by_user = ratings.groupby("user_id")["movie_id"].agg(set).to_dict()

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        seen = self._seen_by_user.get(user_id, set())
        top = []
        for movie_id in self._ranked_movie_ids:
            if movie_id in seen:
                continue
            top.append(ScoredItem(movie_id=movie_id, score=self._scores[movie_id]))
            if len(top) == k:
                break
        return top
