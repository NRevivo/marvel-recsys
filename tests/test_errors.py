import numpy as np
import pandas as pd
import pytest

from recsys.evaluation.errors import (
    film_table,
    random_ndcg_at_5,
    recall_with_interval,
    split_evenly_within,
    taste_diversity,
)
from recsys.evaluation.metrics import ndcg_at_k


@pytest.mark.parametrize(("liked", "candidates"), [(1, 40), (3, 20), (8, 12), (2, 4)])
def test_random_ndcg_is_the_average_of_random_orders(liked, candidates):
    rng = np.random.default_rng(0)
    films = set(range(liked))
    scores = [ndcg_at_k(list(rng.permutation(candidates)), films, 5) for _ in range(20_000)]
    assert random_ndcg_at_5(liked, candidates) == pytest.approx(np.mean(scores), abs=0.01)


def test_taste_diversity():
    vectors = pd.DataFrame([[1, 0], [2, 0], [0, 1]], index=[10, 11, 12])
    assert taste_diversity([10, 11], vectors) == pytest.approx(0)
    assert taste_diversity([10, 12], vectors) == pytest.approx(1)
    assert taste_diversity([10, 11, 12], vectors) == pytest.approx(2 / 3)
    assert np.isnan(taste_diversity([10], vectors))


def test_the_parts_have_the_same_history():
    rng = np.random.default_rng(0)
    history = pd.Series(rng.permutation(900))
    diversity = history / 100 + rng.normal(size=900)  # strongly related
    part = split_evenly_within(diversity, history)
    assert diversity[part == 2].mean() > diversity[part == 0].mean() + 1
    naive = pd.qcut(diversity, 3, labels=False)
    gap = history[part == 2].mean() - history[part == 0].mean()
    assert gap < 0.5 * (history[naive == 2].mean() - history[naive == 0].mean())


def test_film_table_and_recall():
    users = pd.DataFrame({"shown": [[1, 2], [2, 3]], "liked": [[1, 4], [3]]}, index=[100, 200])
    table = film_table(users, seen={100: {3}, 200: {1, 9}}, candidates={1, 2, 3, 4})
    assert table["available"].to_dict() == {1: 1, 2: 2, 3: 1, 4: 2}
    assert table["shown"].to_dict() == {1: 1, 2: 2, 3: 1, 4: 0}
    assert table["liked"].to_dict() == {1: 1, 2: 0, 3: 1, 4: 1}
    assert table["hits"].to_dict() == {1: 1, 2: 0, 3: 1, 4: 0}
    result = recall_with_interval(users, {1, 4})
    assert result["recall"] == 0.5
