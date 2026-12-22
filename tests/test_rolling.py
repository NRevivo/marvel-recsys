import numpy as np
import pandas as pd
import pytest

from recsys.evaluation.rolling import (
    bucket_labels,
    clustered_difference,
    evaluate_step,
    make_rolling_steps,
    summarize,
)
from recsys.models.base import ScoredItem

RELEASES = pd.Series(
    pd.to_datetime(["2020-01-01", "2020-01-01", "2020-01-01", "2021-01-15"]), index=[1, 2, 3, 9]
)


def ratings(rows):
    table = pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "when"])
    seconds = (
        pd.to_datetime(table["when"], format="ISO8601") - pd.Timestamp("1970-01-01")
    ).dt.total_seconds()
    return table.drop(columns="when").assign(timestamp=seconds.astype("int64"))


ROWS = [
    (7, 1, 5.0, "2020-06-01"),
    (8, 1, 4.0, "2020-06-01"),
    (7, 2, 4.0, "2021-01-14 10:00"),  # request the day BEFORE film 9 is released
    (8, 9, 5.0, "2021-01-15 09:00"),  # request on its release day
    (7, 3, 5.0, "2021-01-20"),
    (5, 9, 5.0, "2021-01-20"),  # unknown user
    (8, 2, 5.0, "2021-02-03"),
]


def steps(rows=ROWS):
    return make_rolling_steps(ratings(rows), RELEASES, "2021-01-01", "2021-03-01", 1, 1, 4.0)


class Fixed:
    """Ranks film 9 first, then 3, 2, 1, without the films seen in the history."""

    def __init__(self, history):
        self.seen = history.groupby("user_id")["movie_id"].agg(set).to_dict()

    def recommend(self, user_id, k):
        return [ScoredItem(m, 0.0) for m in (9, 3, 2, 1) if m not in self.seen[user_id]][:k]


def test_history_holds_only_ratings_before_the_step():
    first, second = steps()
    assert sorted(first.history["movie_id"]) == [1, 1]
    assert len(second.history) == 6  # January is history for February, February is not
    assert (pd.to_datetime(second.history["timestamp"], unit="s") < second.start).all()


def test_changing_the_future_changes_no_history_and_no_earlier_request():
    changed = [(u, m, 0.5 if w >= "2021-02" else r, w) for u, m, r, w in ROWS]
    before, after = steps()[0], steps(changed)[0]
    pd.testing.assert_frame_equal(before.history, after.history)
    assert before.requests == after.requests


def test_film_is_eligible_from_its_release_day_and_not_before():
    first, _ = steps()
    rows = evaluate_step(Fixed(first.history), first, RELEASES, [2], [1, 50]).set_index(
        ["user_id", "day"]
    )
    assert rows.loc[(7, pd.Timestamp("2021-01-14")), "top"] == (3, 2)
    assert rows.loc[(8, pd.Timestamp("2021-01-15")), "top"] == (9, 3)
    # Film 2 was rated on the 14th, so on the 20th it is gone from the list.
    assert rows.loc[(7, pd.Timestamp("2021-01-20")), "top"] == (9, 3)


def test_new_film_counts_as_cold_and_unknown_users_are_counted_apart():
    first, second = steps()
    rows = evaluate_step(Fixed(first.history), first, RELEASES, [2], [1, 50])
    summary = summarize(rows, [2], [1, 50])
    assert rows["liked_0"].sum() == 3  # films 2, 9 and 3 all have 0 ratings in the history
    assert summary["recall@2 [0]"] == 1.0
    assert first.unknown_user_requests[0].user_id == 5
    assert second.unknown_user_requests == []


def test_a_model_that_repeats_seen_films_fails():
    first, _ = steps()
    with pytest.raises(AssertionError, match="rated"):
        evaluate_step(Fixed(_nobody()), first, RELEASES, [2], [1])


def _nobody():
    return pd.DataFrame({"user_id": [7, 8], "movie_id": [999, 999]})


def test_window_must_be_whole_steps():
    with pytest.raises(ValueError, match="whole number"):
        make_rolling_steps(ratings(ROWS), RELEASES, "2021-01-01", "2021-02-10", 1, 1, 4.0)


def test_bucket_labels():
    assert bucket_labels([1, 50, 500]) == ["0", "1-49", "50-499", "500+"]


def test_clustered_error_equals_the_paired_one_without_repeated_users():
    rng = np.random.default_rng(0)
    a, b = rng.random(50), rng.random(50)
    mean, error = clustered_difference(a, b, np.arange(50))
    assert mean == pytest.approx((a - b).mean())
    assert error == pytest.approx((a - b).std(ddof=1) / np.sqrt(50))
    # The same 50 requests counted twice add no information: the error must not shrink.
    _, doubled = clustered_difference(np.tile(a, 2), np.tile(b, 2), np.tile(np.arange(50), 2))
    assert doubled == pytest.approx(error)
