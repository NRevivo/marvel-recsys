import itertools

import numpy as np
import pandas as pd
import pytest

from recsys.models.bias import BiasBaseline
from recsys.models.item_knn import ItemKNN


class MeanOnly:
    """Baseline that predicts 3.0 for everyone, so residuals are simply rating - 3."""

    def fit(self, ratings: pd.DataFrame) -> None:
        pass

    def predict(self, user_ids: pd.Series, movie_ids: pd.Series) -> np.ndarray:
        return np.full(len(user_ids), 3.0)


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"]).assign(timestamp=0)


# Residuals (rating - 3):     film 10   film 11   film 12
#   user 1                      +2        +1        -2
#   user 2                      +1        +2         .
#   user 3                      -2         .        +2
#   user 4                      +2         .         .
RATINGS = make_ratings(
    [
        (1, 10, 5.0), (1, 11, 4.0), (1, 12, 1.0),
        (2, 10, 4.0), (2, 11, 5.0),
        (3, 10, 1.0), (3, 12, 5.0),
        (4, 10, 5.0),
    ]
)  # fmt: skip


def fitted(**options) -> ItemKNN:
    model = ItemKNN(MeanOnly(), **options)
    model.fit(RATINGS)
    return model


def sim(model: ItemKNN, i: int, j: int) -> float:
    rows = model._row_of_movie
    return float(model.similarity[rows[i], rows[j]])


def test_similarity_by_hand_uses_co_raters_only():
    model = fitted()
    # Films 10 and 11, co-raters users 1 and 2: (2·1 + 1·2) / (sqrt(4+1) · sqrt(1+4)) = 0.8.
    # Treating missing as 0 would give 4 / (sqrt(4+1+4+4) · sqrt(5)) = 0.50 instead.
    assert sim(model, 10, 11) == pytest.approx(0.8)
    # Films 10 and 12, co-raters 1 and 3: (2·-2 + -2·2) / (sqrt(8) · sqrt(8)) = -1.
    assert sim(model, 10, 12) == pytest.approx(-1.0)
    assert model.support[model._row_of_movie[10], model._row_of_movie[11]] == 2
    assert sim(model, 10, 10) == 0.0  # a film is not its own neighbor


def test_min_support_removes_pairs_with_few_co_raters():
    # Films 11 and 12 share only user 1.
    assert sim(fitted(), 11, 12) == pytest.approx(-1.0)
    assert sim(fitted(min_support=2), 11, 12) == 0.0
    assert sim(fitted(min_support=2), 10, 11) == pytest.approx(0.8)


def test_shrinkage_scales_by_support():
    # n = 2, shrinkage 2: 2 / (2 + 2) · 0.8 = 0.4.
    assert sim(fitted(shrinkage=2), 10, 11) == pytest.approx(0.4)


def test_prediction_by_hand():
    # User 4 rated only film 10 (+2). For film 11: 3 + 0.8·2 / 0.8 = 5.0.
    predicted = fitted().predict(pd.Series([4]), pd.Series([11]))
    assert predicted.tolist() == pytest.approx([5.0])


def test_negative_neighbors_are_dropped_unless_asked():
    # User 2 rated 10 (+1) and 11 (+2); both are negative neighbors of film 12.
    pairs = (pd.Series([2]), pd.Series([12]))
    assert fitted().predict(*pairs).tolist() == pytest.approx([3.0])  # no neighbor: baseline
    # With negatives: 3 + (-1·1 + -1·2) / (1 + 1) = 1.5.
    assert fitted(use_negative=True).predict(*pairs).tolist() == pytest.approx([1.5])


def test_k_keeps_the_most_similar_neighbors():
    ratings = pd.concat([RATINGS, make_ratings([(5, 11, 4.0), (5, 12, 1.0)])])
    # User 5 rated 11 (+1) and 12 (-2). Neighbors of film 10: 11 (0.8) and 12 (-1).
    # Adding user 5 does not change similarities with film 10 (user 5 never rated it).
    k1 = ItemKNN(MeanOnly(), k_neighbors=1, use_negative=True)
    k2 = ItemKNN(MeanOnly(), k_neighbors=2, use_negative=True)
    k1.fit(ratings)
    k2.fit(ratings)
    pairs = (pd.Series([5]), pd.Series([10]))
    # k = 1 keeps film 12 (|-1| > 0.8): 3 + (-1·-2) / 1 = 5.
    assert k1.predict(*pairs).tolist() == pytest.approx([5.0])
    # k = 2: 3 + (0.8·1 + -1·-2) / (0.8 + 1) = 3 + 2.8 / 1.8.
    assert k2.predict(*pairs).tolist() == pytest.approx([3 + 2.8 / 1.8])


def test_unseen_user_and_unseen_film_fall_back_to_the_baseline():
    model = fitted()
    predicted = model.predict(pd.Series([99, 1]), pd.Series([10, 77]))
    assert predicted.tolist() == pytest.approx([3.0, 3.0])
    assert model.fallback_share == 1.0


def test_zero_residuals_give_similarity_0_not_nan():
    # Everyone rates exactly the baseline: every norm is 0.
    model = ItemKNN(MeanOnly())
    model.fit(make_ratings([(1, 10, 3.0), (1, 11, 3.0), (2, 10, 3.0), (2, 11, 3.0)]))
    assert np.isfinite(model.similarity).all()
    assert (model.similarity == 0).all()
    assert model.predict(pd.Series([1]), pd.Series([11])).tolist() == [3.0]


def test_ranking_skips_rated_films_and_breaks_ties_by_movie_id():
    model = fitted()
    # User 99 is unknown: every score is 3.0, so the order is by movie id.
    assert [item.movie_id for item in model.recommend(99, 3)] == [10, 11, 12]
    # User 4 rated film 10 only.
    assert 10 not in [item.movie_id for item in model.recommend(4, 3)]


def test_invalid_options_are_rejected():
    with pytest.raises(ValueError):
        ItemKNN(MeanOnly(), k_neighbors=0)


def reference_similarity(ratings: pd.DataFrame, residual: pd.Series, i: int, j: int) -> float:
    """Plain-Python adjusted cosine over co-raters, to check the sparse version."""
    triples = zip(ratings.user_id, ratings.movie_id, residual, strict=True)
    by_user = {(u, m): z for u, m, z in triples}
    users_i = {u for (u, m) in by_user if m == i}
    users_j = {u for (u, m) in by_user if m == j}
    common = users_i & users_j
    num = sum(by_user[(u, i)] * by_user[(u, j)] for u in common)
    den = np.sqrt(sum(by_user[(u, i)] ** 2 for u in common)) * np.sqrt(
        sum(by_user[(u, j)] ** 2 for u in common)
    )
    return num / den if den > 1e-12 else 0.0


def test_sparse_similarity_matches_a_plain_python_reference():
    rng = np.random.default_rng(0)
    rows = [
        (u, m, float(rng.integers(1, 11)) / 2)
        for u in range(30)
        for m in range(8)
        if rng.random() < 0.5
    ]
    ratings = make_ratings(rows)
    baseline = BiasBaseline(item_reg=5, user_reg=5)
    model = ItemKNN(baseline)
    model.fit(ratings)
    residual = pd.Series(
        ratings["rating"].to_numpy() - baseline.predict(ratings["user_id"], ratings["movie_id"])
    )
    for i, j in itertools.combinations(sorted(ratings["movie_id"].unique()), 2):
        assert sim(model, i, j) == pytest.approx(reference_similarity(ratings, residual, i, j))
