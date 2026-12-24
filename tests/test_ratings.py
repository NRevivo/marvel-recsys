import pandas as pd

from recsys.data.ratings import (
    filter_active_users,
    filter_rated_movies,
    filter_until_stable,
    load_ratings_for_movies,
)


def make_ratings(pairs: list[tuple[int, int]]) -> pd.DataFrame:
    return pd.DataFrame(pairs, columns=["user_id", "movie_id"]).assign(rating=4.0, timestamp=0)


def test_load_keeps_only_requested_movies(tmp_path):
    ratings_path = tmp_path / "ratings.csv"
    ratings_path.write_text(
        "userId,movieId,rating,timestamp\n1,10,4.0,100\n1,99,3.0,200\n2,10,5.0,50\n"
    )
    ratings = load_ratings_for_movies(ratings_path, [10])

    assert ratings["movie_id"].tolist() == [10, 10]
    assert list(ratings.columns) == ["user_id", "movie_id", "rating", "timestamp"]


def test_ratings_of_the_same_second_are_ordered_by_film(tmp_path):
    ratings_path = tmp_path / "ratings.csv"
    ratings_path.write_text(
        "userId,movieId,rating,timestamp\n2,10,5.0,50\n1,30,4.0,100\n1,10,3.0,100\n1,20,2.0,100\n"
    )
    ratings = load_ratings_for_movies(ratings_path, [10, 20, 30])

    assert ratings["movie_id"].tolist() == [10, 20, 30, 10]
    assert ratings["rating"].tolist() == [3.0, 2.0, 4.0, 5.0]


def test_user_and_movie_thresholds_are_inclusive():
    ratings = make_ratings([(1, 10), (1, 11), (2, 10)])

    assert filter_active_users(ratings, 2)["user_id"].unique().tolist() == [1]
    assert filter_rated_movies(ratings, 2)["movie_id"].unique().tolist() == [10]


def test_filter_until_stable_repeats_when_rules_interact():
    # Users 1 and 2 rate films 10 and 11. User 3 rates film 10 and film 12, which nobody
    # else rates. Round 1 drops film 12; that leaves user 3 with one rating, so round 2 must
    # drop user 3. A single pass would wrongly keep user 3.
    ratings = make_ratings([(1, 10), (1, 11), (2, 10), (2, 11), (3, 10), (3, 12)])

    filtered, history = filter_until_stable(ratings, min_user_ratings=2, min_movie_ratings=2)

    kept_pairs = set(zip(filtered["user_id"], filtered["movie_id"], strict=True))
    assert kept_pairs == {(1, 10), (1, 11), (2, 10), (2, 11)}
    assert len(history) > 2  # more than one round was needed
