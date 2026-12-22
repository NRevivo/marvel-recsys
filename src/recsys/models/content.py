"""Content-based model: recommend films whose content vector is close to what the user liked.

Profile x_u = mean of the vectors of the films the user liked (rating >= 4).
Score s_uj = cosine(x_u, x_j) for every film j the user has not rated.

It needs no other users, so it can recommend a film nobody has rated yet. A user with no
liked film has no profile; those users get the `fallback` model's list.
"""

import numpy as np
import pandas as pd

from recsys.models.base import Recommender, ScoredItem


class ContentRecommender:
    def __init__(
        self, item_vectors: pd.DataFrame, fallback: Recommender, relevant_rating: float = 4.0
    ) -> None:
        """`item_vectors`: one row per recommendable film, indexed by movie_id."""
        self.movie_ids = item_vectors.index.to_numpy()
        lengths = np.linalg.norm(item_vectors.to_numpy(dtype=float), axis=1, keepdims=True)
        self.unit_vectors = item_vectors.to_numpy(dtype=float) / np.where(lengths == 0, 1, lengths)
        self.row_of_movie = {movie_id: row for row, movie_id in enumerate(self.movie_ids)}
        self.fallback = fallback
        self.relevant_rating = relevant_rating
        self._liked_by_user: dict[int, set[int]] = {}
        self._seen_by_user: dict[int, set[int]] = {}

    def fit(self, ratings: pd.DataFrame) -> None:
        liked = ratings[ratings["rating"] >= self.relevant_rating]
        self._liked_by_user = liked.groupby("user_id")["movie_id"].agg(set).to_dict()
        self._seen_by_user = ratings.groupby("user_id")["movie_id"].agg(set).to_dict()
        self.fallback.fit(ratings)

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        scores = self.scores(user_id)
        if scores is None:
            return self.fallback.recommend(user_id, k)
        return self._top_unseen(scores, self._seen_by_user.get(user_id, set()), k)

    def scores(self, user_id: int) -> np.ndarray | None:
        """Cosine of every film (order of `movie_ids`); None for a user with no liked film."""
        liked_rows = [
            self.row_of_movie[m]
            for m in self._liked_by_user.get(user_id, ())
            if m in self.row_of_movie
        ]
        return self.score_from_rows(liked_rows) if liked_rows else None

    def score_from_rows(self, liked_rows: list[int]) -> np.ndarray:
        """Cosine between the mean liked vector and every film (also used for onboarding picks)."""
        profile = self.unit_vectors[liked_rows].mean(axis=0)
        profile_length = np.linalg.norm(profile)
        if profile_length == 0:
            return np.zeros(len(self.movie_ids))
        return self.unit_vectors @ (profile / profile_length)

    def _top_unseen(self, scores: np.ndarray, seen: set[int], k: int) -> list[ScoredItem]:
        # Stable sort on -score: ties keep movie id order, so results are repeatable.
        top = []
        for row in np.argsort(-scores, kind="stable"):
            movie_id = int(self.movie_ids[row])
            if movie_id in seen:
                continue
            top.append(ScoredItem(movie_id=movie_id, score=float(scores[row])))
            if len(top) == k:
                break
        return top
