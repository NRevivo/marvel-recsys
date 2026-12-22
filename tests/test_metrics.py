import math

import pytest

from recsys.evaluation.metrics import mae, ndcg_at_k, precision_at_k, recall_at_k, rmse


def test_perfect_list_has_ndcg_1():
    assert ndcg_at_k([1, 2, 3], {1, 2, 3}, k=3) == pytest.approx(1.0)


def test_list_with_no_hits_has_ndcg_0():
    assert ndcg_at_k([4, 5, 6], {1, 2}, k=3) == 0.0


def test_ndcg_by_hand():
    # One relevant film, found at rank 2: DCG = 1/log2(3), IDCG = 1/log2(2) = 1.
    assert ndcg_at_k([9, 1, 8], {1}, k=3) == pytest.approx(1 / math.log2(3))


def test_ndcg_rewards_earlier_hits():
    assert ndcg_at_k([1, 9, 8], {1}, k=3) > ndcg_at_k([9, 8, 1], {1}, k=3)


def test_ndcg_ideal_uses_at_most_k_relevant_films():
    # 4 relevant films but k=2: a list with 2 hits on top is already perfect.
    assert ndcg_at_k([1, 2], {1, 2, 3, 4}, k=2) == pytest.approx(1.0)


def test_hits_after_k_do_not_count():
    assert ndcg_at_k([9, 8, 1], {1}, k=2) == 0.0
    assert precision_at_k([9, 8, 1], {1}, k=2) == 0.0


def test_precision_at_3_with_one_hit_is_one_third():
    assert precision_at_k([1, 9, 8], {1}, k=3) == pytest.approx(1 / 3)


def test_precision_divides_by_k_when_list_is_short():
    assert precision_at_k([1], {1}, k=5) == pytest.approx(1 / 5)


def test_recall_by_hand():
    assert recall_at_k([1, 9, 2], {1, 2, 3, 4}, k=3) == pytest.approx(2 / 4)


def test_user_with_no_relevant_films_is_rejected():
    with pytest.raises(ValueError):
        ndcg_at_k([1, 2], set(), k=2)


def test_rmse_and_mae_on_a_known_example():
    # Errors 1 and 3: RMSE = sqrt((1 + 9) / 2) = sqrt(5); MAE = (1 + 3) / 2 = 2.
    assert rmse([4.0, 2.0], [3.0, 5.0]) == pytest.approx(5**0.5)
    assert mae([4.0, 2.0], [3.0, 5.0]) == pytest.approx(2.0)


def test_rating_errors_need_matching_lengths():
    with pytest.raises(ValueError):
        rmse([4.0], [3.0, 5.0])


def test_rating_errors_accept_numpy_arrays():
    # The evaluator passes arrays; `not array` raises for arrays longer than 1.
    import numpy as np

    assert rmse(np.array([4.0, 2.0]), np.array([3.0, 5.0])) == pytest.approx(5**0.5)
