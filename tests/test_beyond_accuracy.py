import numpy as np
import pytest

from recsys.evaluation.beyond_accuracy import (
    clustered_interval,
    coverage,
    exposure,
    gini,
    intra_list_diversity,
    jaccard_distances,
    mean_pairwise,
    novelty,
)

LISTS = np.array([[0, 1], [1, 0], [1, 2], [3, 4]])


def test_jaccard_ignores_order_and_counts_shared_titles():
    d = jaccard_distances(LISTS, 6)
    assert d[0, 1] == 0  # same titles, other order
    assert d[0, 2] == pytest.approx(1 - 1 / 3)  # one shared of three
    assert d[0, 3] == 1
    assert mean_pairwise(d) == pytest.approx((0 + 2 / 3 + 1 + 2 / 3 + 1 + 1) / 6)


def test_weights_equal_repeating_the_users_without_self_pairs():
    d = jaccard_distances(LISTS, 6)
    repeated = [0, 0, 2, 3]
    pairs = [d[a, b] for i, a in enumerate(repeated) for b in repeated[:i] if a != b]
    # The pair (0, 0) is left out of the sum and of the count.
    assert mean_pairwise(d, np.array([2.0, 0, 1, 1])) == pytest.approx(np.mean(pairs))


def test_diversity_is_zero_for_twins_and_one_for_strangers():
    vectors = np.array([[1.0, 0], [1, 0], [0, 1]])
    np.testing.assert_allclose(intra_list_diversity(np.array([[0, 1], [0, 2]]), vectors), [0, 1])


def test_novelty_is_in_bits():
    np.testing.assert_allclose(novelty(np.array([[0, 1]]), np.array([0.5, 1 / 32])), [3])


def test_coverage_exposure_and_gini():
    assert coverage(LISTS, 6) == pytest.approx(5 / 6)
    np.testing.assert_allclose(exposure(LISTS, 6), [0.5, 0.75, 0.25, 0.25, 0.25, 0])
    assert gini(np.ones(4)) == pytest.approx(0)
    assert gini(np.array([0, 0, 0, 1.0])) == pytest.approx(0.75)


def test_interval_contains_the_mean_and_is_repeatable():
    values = np.random.default_rng(0).normal(size=200)

    def mean(w):
        return w @ values / w.sum()

    low, high = clustered_interval(mean, 200, 500, seed=1)
    assert low < values.mean() < high
    assert [low, high] == clustered_interval(mean, 200, 500, seed=1)
