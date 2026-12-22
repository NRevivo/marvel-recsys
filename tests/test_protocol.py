"""The activity rules must be computed on the history only (no peeking at the future)."""

import pandas as pd

from recsys.evaluation.protocol import make_evaluation_data

JUN_2021 = 1_622_505_600  # 2021-06-01: train
AUG_2021 = 1_627_776_000  # 2021-08-01: validation
AUG_2022 = 1_659_312_000  # 2022-08-01: test


def ratings_for(user_id: int, movie_ids: list[int], timestamp: int) -> list[tuple]:
    return [(user_id, m, 4.0, timestamp) for m in movie_ids]


RATINGS = pd.DataFrame(
    # User 1: 2 ratings before the cutoff, 3 after. Only 5 in total over the timeline.
    ratings_for(1, [10, 11], JUN_2021)
    + ratings_for(1, [12, 13, 14], AUG_2021)
    + ratings_for(2, [10, 11], JUN_2021)
    + ratings_for(3, [10, 11], JUN_2021)
    + ratings_for(3, [10], AUG_2022),
    columns=["user_id", "movie_id", "rating", "timestamp"],
)


def make(min_user_ratings: int, final: bool = False):
    return make_evaluation_data(
        RATINGS, "2021-07-01", "2022-07-01", min_user_ratings, 1, final=final
    )


def test_user_rule_uses_history_only():
    # Over the whole timeline user 1 has 5 ratings; in train only 2. With min 3 they must be
    # dropped from the history, so they count as a new user, not an evaluated one.
    data = make(min_user_ratings=3)
    assert 1 not in set(data.history["user_id"])


def test_history_never_contains_target_period_ratings():
    data = make(min_user_ratings=1)
    assert data.history["timestamp"].max() < data.target["timestamp"].min()
    assert data.target_name == "validation"
    assert len(data.target) == 3  # raw: the target is never filtered


def test_final_run_recomputes_the_rules_on_train_plus_validation():
    data = make(min_user_ratings=3, final=True)
    # On train + validation user 1 has 5 ratings, so now they pass.
    assert 1 in set(data.history["user_id"])
    assert data.target_name == "test"
