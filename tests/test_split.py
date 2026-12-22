import pandas as pd
import pytest

from recsys.data.split import split_by_time

JAN_1_2021 = 1_609_459_200
JUL_1_2021 = 1_625_097_600
JUL_1_2022 = 1_656_633_600


@pytest.fixture
def ratings() -> pd.DataFrame:
    timestamps = [
        JAN_1_2021,
        JUL_1_2021 - 1,
        JUL_1_2021,
        JUL_1_2022 - 1,
        JUL_1_2022,
        JUL_1_2022 + 5,
    ]
    return pd.DataFrame(
        {
            "user_id": [1, 2, 1, 3, 2, 1],
            "movie_id": [10, 11, 12, 13, 14, 15],
            "timestamp": timestamps,
        }
    )


def test_each_rating_lands_in_exactly_one_part(ratings):
    split = split_by_time(ratings, "2021-07-01", "2022-07-01")

    assert split.train["movie_id"].tolist() == [10, 11]
    assert split.validation["movie_id"].tolist() == [12, 13]  # start date is inclusive
    assert split.test["movie_id"].tolist() == [14, 15]


def test_parts_are_ordered_in_time_with_no_overlap(ratings):
    split = split_by_time(ratings, "2021-07-01", "2022-07-01")

    assert split.train["timestamp"].max() < split.validation["timestamp"].min()
    assert split.validation["timestamp"].max() < split.test["timestamp"].min()
    assert len(split.train) + len(split.validation) + len(split.test) == len(ratings)


def test_cutoffs_in_wrong_order_are_rejected(ratings):
    with pytest.raises(ValueError):
        split_by_time(ratings, "2022-07-01", "2021-07-01")


def test_no_rating_is_in_two_parts(ratings):
    split = split_by_time(ratings, "2021-07-01", "2022-07-01")
    keys = ["user_id", "movie_id", "timestamp"]
    parts = [split.train, split.validation, split.test]
    for i, first in enumerate(parts):
        for second in parts[i + 1 :]:
            assert first.merge(second, on=keys).empty
