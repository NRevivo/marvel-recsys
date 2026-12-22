"""Split ratings by a global time cutoff.

Every rating before `validation_start` is train, ratings from `validation_start` up to
`test_start` are validation, the rest is test. Unlike a per-user split, no rating in train is
later than any rating in validation or test, so a model never learns from the future.
"""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class TimeSplit:
    """Three disjoint, time-ordered parts of the ratings."""

    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame


def split_by_time(ratings: pd.DataFrame, validation_start: str, test_start: str) -> TimeSplit:
    """Split ratings at two dates (inclusive start, e.g. '2021-07-01').

    Expects a `timestamp` column in Unix seconds (UTC).
    """
    validation_start_seconds = _to_unix_seconds(validation_start)
    test_start_seconds = _to_unix_seconds(test_start)
    if validation_start_seconds >= test_start_seconds:
        raise ValueError("validation_start must be before test_start")

    timestamps = ratings["timestamp"]
    is_train = timestamps < validation_start_seconds
    is_test = timestamps >= test_start_seconds
    is_validation = ~is_train & ~is_test
    return TimeSplit(
        train=ratings[is_train].reset_index(drop=True),
        validation=ratings[is_validation].reset_index(drop=True),
        test=ratings[is_test].reset_index(drop=True),
    )


def _to_unix_seconds(date: str) -> int:
    return int(pd.Timestamp(date, tz="UTC").timestamp())
