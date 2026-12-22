import numpy as np
import pandas as pd
import pytest

from recsys.evaluation.evaluator import evaluate, evaluate_rating_prediction, evaluate_scenarios
from recsys.models.base import ScoredItem
from recsys.models.bias import BiasBaseline


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"]).assign(timestamp=0)


class FixedListModel:
    """Returns the same list to everyone, so the expected metrics can be worked out by hand."""

    def __init__(self, movie_ids: list[int]) -> None:
        self.movie_ids = movie_ids

    def fit(self, ratings: pd.DataFrame) -> None:
        pass

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        return [ScoredItem(movie_id=m, score=0.0) for m in self.movie_ids[:k]]


HISTORY = make_ratings([(1, 1, 4.0), (2, 1, 4.0), (3, 1, 4.0)])
TARGET = make_ratings(
    [
        (1, 20, 5.0),  # user 1 liked 20: hit at rank 1
        (2, 30, 2.0),  # user 2 liked nothing: not evaluated
        (3, 40, 4.0),  # user 3 liked 40: not in the list
        (9, 20, 5.0),  # user 9 has no history: a new user, skipped
    ]
)


def test_metrics_are_averaged_over_eligible_users_only():
    result = evaluate(FixedListModel([20, 21]), HISTORY, TARGET, ks=[2], relevant_rating=4.0)

    assert result.num_users_evaluated == 2  # users 1 and 3
    assert result.num_new_users_skipped == 1  # user 9
    assert result.num_users_without_liked_film == 1  # user 2
    assert result.metrics["ndcg@2"] == pytest.approx((1.0 + 0.0) / 2)
    assert result.metrics["precision@2"] == pytest.approx((0.5 + 0.0) / 2)
    assert result.metrics["recall@2"] == pytest.approx((1.0 + 0.0) / 2)


def test_recommending_a_seen_film_fails_loudly():
    with pytest.raises(AssertionError, match="already rated"):
        evaluate(FixedListModel([1, 20]), HISTORY, TARGET, ks=[2], relevant_rating=4.0)


def test_rating_prediction_scores_only_users_with_history():
    history = pd.DataFrame(
        {"user_id": [1, 1], "movie_id": [10, 11], "rating": [4.0, 2.0], "timestamp": 0}
    )
    # User 1 (known) rates a new film 12; user 2 (new) is left out.
    target = pd.DataFrame(
        {"user_id": [1, 2], "movie_id": [12, 10], "rating": [5.0, 1.0], "timestamp": 1}
    )

    result = evaluate_rating_prediction(BiasBaseline(item_reg=0, user_reg=0), history, target)

    # μ = 3, b_1 = 0, film 12 unknown -> predicted 3, actual 5: error 2.
    assert result.num_ratings == 1
    assert result.num_ratings_of_new_films == 1
    assert result.rmse == pytest.approx(2.0)


# Scenario example. Candidates 20-24. Warm (rated in history): 20, 21, 22. Cold: 23, 24.
SCENARIO_HISTORY = make_ratings([(1, 20, 4.0), (2, 21, 4.0), (3, 22, 2.0)])
SCENARIO_TARGET = make_ratings(
    [
        (1, 23, 5.0),  # user 1 liked cold 23 and warm 21
        (1, 21, 4.0),
        (2, 22, 4.5),  # user 2 liked warm 22 only
        (3, 24, 4.0),  # user 3 liked cold 24 only
    ]
)
CANDIDATES = {20, 21, 22, 23, 24}


class UnseenOrderModel:
    """Ranks a fixed order, skipping what the user rated (like every real model)."""

    def __init__(self, order: list[int]) -> None:
        self.order = order

    def fit(self, ratings: pd.DataFrame) -> None:
        self.seen = ratings.groupby("user_id")["movie_id"].agg(set).to_dict()

    def recommend(self, user_id: int, k: int) -> list[ScoredItem]:
        unseen = [m for m in self.order if m not in self.seen.get(user_id, set())]
        return [ScoredItem(movie_id=m, score=0.0) for m in unseen[:k]]


def scenarios(order: list[int]):
    return evaluate_scenarios(
        UnseenOrderModel(order), SCENARIO_HISTORY, SCENARIO_TARGET, CANDIDATES, [1], 4.0
    )


def test_warm_scenario_drops_cold_films_from_lists_and_relevant_sets():
    report = scenarios([23, 21, 22, 24, 20])

    # User 1: warm list [21, 22], relevant {21}: hit at rank 1. User 2: warm list
    # [22, 20], relevant {22}: hit. User 3 has no warm liked film: not eligible.
    assert report.warm.num_users == 2
    assert report.warm.num_candidates == 3
    assert report.warm.metrics["ndcg@1"] == pytest.approx(1.0)
    assert report.warm.num_hits[1] == 2


def test_full_scenario_matches_the_original_protocol():
    order = [23, 21, 22, 24, 20]
    report = scenarios(order)
    original = evaluate(UnseenOrderModel(order), SCENARIO_HISTORY, SCENARIO_TARGET, [1], 4.0)

    assert report.full.metrics == pytest.approx(original.metrics)
    assert report.full.num_users == original.num_users_evaluated == 3


def test_cold_recall_counts_cold_hits_inside_the_full_list():
    report = scenarios([23, 21, 22, 24, 20])

    # Top-1 of the full list: user 1 gets 23 (cold, liked), user 3 gets 23 (cold, not liked).
    assert report.cold_in_full.num_users == 2  # users 1 and 3 liked a cold film
    assert report.cold_in_full.metrics["recall@1"] == pytest.approx((1.0 + 0.0) / 2)
    assert report.cold_in_full.num_hits[1] == 1


def test_model_that_ranks_no_cold_film_is_marked_not_rankable():
    report = scenarios([21, 22, 20])  # warm films only, like popularity or bias

    assert not report.cold_only.rankable
    assert np.isnan(report.cold_only.metrics["ndcg@1"])
    assert report.cold_in_full.metrics["recall@1"] == 0.0


def test_coverage_is_distinct_films_shown_over_candidates():
    report = scenarios([23, 21, 22, 24, 20])
    # Top-1 lists over the 3 full-scenario users: 23, 23, 23 -> one film of five.
    assert report.full.coverage[1] == pytest.approx(1 / 5)


def test_rating_predictions_are_clipped_to_the_scale():
    history = make_ratings([(1, 10, 5.0)])
    target = make_ratings([(1, 10, 5.0)])

    class TooHigh:
        def fit(self, ratings):
            pass

        def predict(self, user_ids, movie_ids):
            return np.full(len(user_ids), 6.0)

    # 6.0 is clipped to 5.0, which is exactly right: error 0 instead of 1.
    assert evaluate_rating_prediction(TooHigh(), history, target).rmse == pytest.approx(0.0)
