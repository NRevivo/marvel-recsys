import pandas as pd

from recsys.models.popularity import PopularityRecommender


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"]).assign(timestamp=0)


# Film 10: liked by 3. Film 11: rated by 4 but liked by 1. Film 12: liked by 2.
RATINGS = make_ratings(
    [
        (1, 10, 5.0), (2, 10, 4.0), (3, 10, 4.5),
        (1, 11, 2.0), (2, 11, 1.0), (3, 11, 3.0), (4, 11, 4.0),
        (4, 12, 5.0), (5, 12, 4.0),
    ]
)  # fmt: skip


def test_ranks_by_liked_count_by_default():
    model = PopularityRecommender()
    model.fit(RATINGS)
    assert [item.movie_id for item in model.recommend(user_id=99, k=3)] == [10, 12, 11]


def test_ranks_by_all_ratings_when_asked():
    model = PopularityRecommender(min_rating=None)
    model.fit(RATINGS)
    assert [item.movie_id for item in model.recommend(user_id=99, k=3)] == [11, 10, 12]


def test_never_recommends_films_the_user_rated():
    model = PopularityRecommender()
    model.fit(RATINGS)
    # User 4 rated 11 and 12, so only 10 is left even when asking for 3.
    assert [item.movie_id for item in model.recommend(user_id=4, k=3)] == [10]
