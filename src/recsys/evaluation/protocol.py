"""Turn the raw Marvel ratings into (history, target) for one evaluation run, without leakage.

Order matters:
1. Split the raw ratings by time (`split_by_time`).
2. Apply the activity rules (users >= 5 ratings, films >= 50, repeated until stable) to the
   history only. A rule computed on the whole timeline would keep a user who had 1 rating
   before the cutoff and 4 after it: the decision to include them would use the future.
3. Keep the target raw. It is the ground truth; who is evaluated is decided by the history
   (the evaluator scores users who appear in the filtered history).

Validation run: history = train, target = validation.
Final run:      history = train + validation, target = test (rules recomputed on that history).

Availability (added 2026-12-21, needs verified release dates, `resources/marvel/release_dates.csv`).
The simulated recommendation is issued at the window start T0 (the history ends there) and the
list stays in front of the user until the window end T1. Rules:
- A rating given before the title's release date is not a real viewing (pre-release "hype"
  ratings; MovieLens accepts them) and is dropped from history and target alike.
- availability="window_end" (main): a title is a candidate if released before T1. Titles
  released INSIDE the window (No Way Home in validation) are candidates: they become
  watchable while the list is shown, and their release schedule is public catalog metadata,
  not user behavior. Titles released at or after T1 are not candidates.
- availability="window_start" (strict sensitivity check): only titles released before T0.
  Titles released inside the window are then excluded everywhere, so the cold scenario empties.
Unavailable titles are removed from every model's list by the evaluator, and from relevant
sets, ideal rankings (IDCG) and the coverage denominator, the same way for every model.
"""

from dataclasses import dataclass

import pandas as pd

from recsys.data.ratings import filter_until_stable
from recsys.data.split import split_by_time

AVAILABILITY_MODES = ("window_end", "window_start")


@dataclass(frozen=True)
class EvaluationData:
    history: pd.DataFrame  # filtered past: what models are fit on
    target: pd.DataFrame  # raw future: what recommendations are judged against
    target_name: str  # "validation" or "test"
    num_history_ratings_before_filter: int
    # Availability (empty / None / 0 when no release dates are given: the original protocol).
    candidate_movie_ids: frozenset[int] | None = None  # None: every catalog film
    unavailable_movie_ids: frozenset[int] = frozenset()
    availability_cutoff: str | None = None  # titles released before this date are candidates
    num_pre_release_ratings_dropped: int = 0


def drop_pre_release_ratings(
    ratings: pd.DataFrame, release_dates: pd.Series
) -> tuple[pd.DataFrame, int]:
    """Drop ratings given before the film's release (release_dates: movie_id -> Timestamp).

    A film with no known release date keeps all its ratings.
    """
    released = pd.to_datetime(ratings["movie_id"].map(release_dates))
    rated = pd.to_datetime(ratings["timestamp"], unit="s")
    too_early = (rated < released).fillna(False).to_numpy(dtype=bool)
    return ratings[~too_early].reset_index(drop=True), int(too_early.sum())


def available_movie_ids(release_dates: pd.Series, as_of: str) -> frozenset[int]:
    """Films released strictly before `as_of` (release_dates: movie_id -> Timestamp)."""
    return frozenset(int(m) for m in release_dates.index[release_dates < pd.Timestamp(as_of)])


def make_evaluation_data(
    ratings: pd.DataFrame,
    validation_start: str,
    test_start: str,
    min_user_ratings: int,
    min_movie_ratings: int,
    final: bool = False,
    release_dates: pd.Series | None = None,
    test_end: str | None = None,
    availability: str = "window_end",
) -> EvaluationData:
    """Build history and target for a validation run (default) or the final test run.

    With `release_dates` (movie_id -> Timestamp, every catalog film) the availability rules
    above apply; without them this is the original protocol. The final run needs `test_end`
    (end of the test window) for availability="window_end".
    """
    if availability not in AVAILABILITY_MODES:
        raise ValueError(f"availability must be one of {AVAILABILITY_MODES}")
    num_dropped = 0
    if release_dates is not None:
        ratings, num_dropped = drop_pre_release_ratings(ratings, release_dates)
    split = split_by_time(ratings, validation_start, test_start)
    if final:
        raw_history = pd.concat([split.train, split.validation], ignore_index=True)
        target, target_name = split.test, "test"
    else:
        raw_history, target, target_name = split.train, split.validation, "validation"
    history, _ = filter_until_stable(raw_history, min_user_ratings, min_movie_ratings)
    candidates, unavailable, cutoff = None, frozenset(), None
    if release_dates is not None:
        window_start, window_end = (
            (test_start, test_end) if final else (validation_start, test_start)
        )
        cutoff = window_end if availability == "window_end" else window_start
        if cutoff is None:
            raise ValueError("The final run needs test_end to decide which titles are available")
        candidates = available_movie_ids(release_dates, cutoff)
        unavailable = frozenset(int(m) for m in release_dates.index) - candidates
    return EvaluationData(
        history=history,
        target=target,
        target_name=target_name,
        num_history_ratings_before_filter=len(raw_history),
        candidate_movie_ids=candidates,
        unavailable_movie_ids=unavailable,
        availability_cutoff=cutoff,
        num_pre_release_ratings_dropped=num_dropped,
    )
