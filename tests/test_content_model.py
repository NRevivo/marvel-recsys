import pandas as pd

from recsys.models.base import ScoredItem
from recsys.models.content import ContentRecommender

# Films 1 and 2 point the same way (similar); film 3 is in between; film 4 is opposite.
VECTORS = pd.DataFrame(
    {"a": [1.0, 0.9, 0.5, -1.0], "b": [0.0, 0.1, 0.5, 0.0]},
    index=pd.Index([1, 2, 3, 4], name="movie_id"),
)


class FallbackModel:
    def fit(self, ratings: pd.DataFrame) -> None:
        self.was_fit = True

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        return [ScoredItem(movie_id=99, score=0.0)]


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"]).assign(timestamp=0)


def make_model() -> ContentRecommender:
    return ContentRecommender(VECTORS, fallback=FallbackModel())


def test_recommends_films_close_to_liked_ones_first():
    model = make_model()
    model.fit(make_ratings([(7, 1, 5.0)]))
    assert [item.movie_id for item in model.recommend(7, k=3)] == [2, 3, 4]


def test_disliked_films_do_not_shape_the_profile():
    model = make_model()
    # User likes 4 and dislikes 1: the profile is film 4 alone, so 2 (close to 1) comes last.
    model.fit(make_ratings([(7, 4, 4.5), (7, 1, 1.0)]))
    assert [item.movie_id for item in model.recommend(7, k=2)] == [3, 2]


def test_never_recommends_rated_films():
    model = make_model()
    model.fit(make_ratings([(7, 1, 5.0), (7, 2, 2.0)]))
    assert 2 not in [item.movie_id for item in model.recommend(7, k=3)]


def test_user_with_no_liked_film_gets_the_fallback():
    model = make_model()
    model.fit(make_ratings([(7, 1, 2.0)]))
    assert model.fallback.was_fit
    assert [item.movie_id for item in model.recommend(7, k=3)] == [99]
