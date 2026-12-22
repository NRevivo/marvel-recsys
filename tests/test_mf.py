import numpy as np
import pandas as pd
import pytest

from recsys.models.mf import MatrixFactorization


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"])


def low_rank_ratings(n_users=40, n_items=12, rank=2, seed=0) -> pd.DataFrame:
    """Every user rates every film; ratings = 3 + a rank-2 taste signal (exactly learnable)."""
    rng = np.random.default_rng(seed)
    p = rng.normal(0, 0.8, (n_users, rank))
    q = rng.normal(0, 0.8, (n_items, rank))
    matrix = 3.0 + p @ q.T
    users, items = np.meshgrid(np.arange(n_users), np.arange(n_items), indexing="ij")
    return pd.DataFrame(
        {
            "user_id": users.ravel() + 1,
            "movie_id": items.ravel() + 100,
            "rating": matrix.ravel(),
        }
    )


def test_gradient_matches_finite_differences():
    """The analytic gradient of J (mean of the per-rating losses) must match a numerical one."""
    ratings = low_rank_ratings(n_users=5, n_items=4)
    model = MatrixFactorization(
        n_factors=3, factor_reg=0.3, bias_reg=0.2, max_epochs=1, min_epochs=1, seed=1
    )
    model.fit(ratings)  # one epoch, so the parameters are not at a special point
    users = model.user_ids.get_indexer(ratings["user_id"])
    items = model.movie_ids.get_indexer(ratings["movie_id"])
    values = ratings["rating"].to_numpy()
    analytic = [g / len(values) for g in model.summed_gradients(users, items, values)]
    params = [model.user_bias, model.item_bias, model.user_factors, model.item_factors]
    eps = 1e-6
    for param, grad in zip(params, analytic, strict=True):
        flat, flat_grad = param.reshape(-1), grad.reshape(-1)
        for index in range(flat.size):
            original = flat[index]
            flat[index] = original + eps
            up = model.objective(ratings)
            flat[index] = original - eps
            down = model.objective(ratings)
            flat[index] = original
            assert (up - down) / (2 * eps) == pytest.approx(flat_grad[index], abs=1e-7)


def test_objective_falls_and_low_rank_data_is_recovered():
    ratings = low_rank_ratings()
    model = MatrixFactorization(
        n_factors=2,
        learning_rate=0.05,
        factor_reg=0.0,
        bias_reg=0.0,
        batch_size=8,
        max_epochs=300,
        tolerance=1e-9,
        seed=0,
    )
    model.fit(ratings)
    objectives = [entry["objective"] for entry in model.history]
    assert objectives[-1] < objectives[0]
    assert model.history[-1]["train_rmse"] < 0.05


def test_same_seed_same_model_and_other_seed_differs():
    ratings = low_rank_ratings()
    a = MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, seed=7)
    b = MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, seed=7)
    c = MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, seed=8)
    for model in (a, b, c):
        model.fit(ratings)
    np.testing.assert_array_equal(a.item_factors, b.item_factors)
    assert not np.allclose(a.item_factors, c.item_factors)


def test_training_stops_when_the_objective_stops_improving():
    model = MatrixFactorization(n_factors=2, max_epochs=500, tolerance=1e-2, patience=3, seed=0)
    model.fit(low_rank_ratings())
    assert model.converged
    assert len(model.history) < 500


def test_min_epochs_and_patience_ignore_a_short_plateau():
    # tolerance 1.0 means "never counts as progress": the stop comes exactly after
    # max(min_epochs, patience) epochs, never earlier.
    model = MatrixFactorization(
        n_factors=2, max_epochs=100, min_epochs=12, patience=5, tolerance=1.0, max_decays=0
    )
    model.fit(low_rank_ratings())
    assert len(model.history) == 12
    model = MatrixFactorization(
        n_factors=2, max_epochs=100, min_epochs=1, patience=7, tolerance=1.0, max_decays=0
    )
    model.fit(low_rank_ratings())
    assert len(model.history) == 7


def test_each_plateau_halves_the_learning_rate_before_stopping():
    model = MatrixFactorization(
        n_factors=2,
        learning_rate=0.04,
        max_epochs=100,
        min_epochs=1,
        patience=3,
        tolerance=1.0,
        max_decays=2,
    )
    model.fit(low_rank_ratings())
    rates = [entry["learning_rate"] for entry in model.history]
    assert rates == [0.04] * 3 + [0.02] * 3 + [0.01] * 3
    assert model.converged


def test_hitting_max_epochs_is_reported_as_not_converged():
    model = MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, tolerance=0, seed=0)
    model.fit(low_rank_ratings())
    assert not model.converged
    assert set(model.history[0]) >= {"objective", "gradient_norm", "factor_term_std"}


def test_als_never_increases_the_objective():
    model = MatrixFactorization(
        n_factors=2, solver="als", factor_reg=0.1, bias_reg=0.1, max_epochs=15, min_epochs=15
    )
    model.fit(low_rank_ratings())
    objectives = [entry["objective"] for entry in model.history]
    assert all(b <= a + 1e-12 for a, b in zip(objectives, objectives[1:], strict=False))


def test_als_block_update_is_a_stationary_point_of_its_block():
    # After a user sweep, the gradient of J with respect to every user parameter is zero.
    ratings = low_rank_ratings(n_users=6, n_items=5)
    model = MatrixFactorization(
        n_factors=2, solver="als", factor_reg=0.3, bias_reg=0.2, max_epochs=1, min_epochs=1
    )
    model.fit(ratings)  # one full sweep: users, then films
    users = model.user_ids.get_indexer(ratings["user_id"])
    items = model.movie_ids.get_indexer(ratings["movie_id"])
    values = ratings["rating"].to_numpy()
    _, g_item_bias, _, g_item_factors = model.summed_gradients(users, items, values)
    np.testing.assert_allclose(g_item_bias, 0, atol=1e-9)  # films were updated last
    np.testing.assert_allclose(g_item_factors, 0, atol=1e-9)


def test_sgd_and_als_reach_the_same_objective_on_easy_data():
    ratings = low_rank_ratings()
    options = dict(n_factors=2, factor_reg=0.05, bias_reg=0.05, seed=0)
    sgd = MatrixFactorization(**options, learning_rate=0.02, batch_size=8, max_epochs=400)
    als = MatrixFactorization(**options, solver="als", max_epochs=200)
    sgd.fit(ratings)
    als.fit(ratings)
    assert sgd.objective(ratings) == pytest.approx(als.objective(ratings), rel=0.02)


def test_als_needs_positive_regularization():
    with pytest.raises(ValueError, match="ALS"):
        MatrixFactorization(solver="als", factor_reg=0.0)


def test_too_high_learning_rate_raises():
    model = MatrixFactorization(n_factors=2, learning_rate=10.0, batch_size=64, seed=0)
    with pytest.raises(FloatingPointError, match="diverged"):
        model.fit(low_rank_ratings())


def test_unseen_user_and_film_fall_back_to_biases():
    model = MatrixFactorization(n_factors=2, max_epochs=5, min_epochs=1, seed=0)
    model.fit(low_rank_ratings())
    user_row, item_row = 0, 0
    user_id, movie_id = model.user_ids[user_row], model.movie_ids[item_row]
    mu = model.global_mean
    prediction = model.predict(pd.Series([999, user_id, 999]), pd.Series([movie_id, 555, 555]))
    assert prediction[0] == pytest.approx(mu + model.item_bias[item_row])  # new user
    assert prediction[1] == pytest.approx(mu + model.user_bias[user_row])  # new film
    assert prediction[2] == pytest.approx(mu)  # both new


def test_recommend_skips_seen_films_and_ranks_new_users_by_film_bias():
    ratings = make_ratings([(1, 10, 5.0), (1, 11, 1.0), (2, 10, 4.0), (2, 12, 3.0)])
    model = MatrixFactorization(n_factors=2, max_epochs=20, seed=0)
    model.fit(ratings)
    assert [item.movie_id for item in model.recommend(1, 5)] == [12]
    new_user = [item.movie_id for item in model.recommend(999, 5)]
    by_bias = model.movie_ids[np.argsort(-model.item_bias, kind="stable")].tolist()
    assert new_user == by_bias


def test_ties_are_broken_by_lower_movie_id():
    ratings = make_ratings([(1, 30, 3.0), (1, 20, 3.0), (1, 10, 3.0)])
    model = MatrixFactorization(n_factors=0, max_epochs=5, min_epochs=1, seed=0)
    model.fit(ratings)  # one user rated all three the same: equal biases, no factors
    assert [item.movie_id for item in model.recommend(999, 3)] == [10, 20, 30]


def test_user_bias_does_not_change_the_order():
    model = MatrixFactorization(n_factors=2, max_epochs=5, min_epochs=1, seed=0)
    model.fit(low_rank_ratings())
    user_id = model.user_ids[3]
    before = [item.movie_id for item in model.recommend(user_id, 12)]
    model.user_bias[3] += 2.0
    assert [item.movie_id for item in model.recommend(user_id, 12)] == before


@pytest.mark.parametrize(
    "options",
    [
        {"n_factors": -1},
        {"learning_rate": 0},
        {"batch_size": 0},
        {"factor_reg": -0.1},
        {"solver": "adam"},
        {"min_epochs": 0},
        {"patience": 0},
        {"lr_decay": 0},
        {"max_decays": -1},
    ],
)
def test_invalid_options_are_rejected(options):
    with pytest.raises(ValueError):
        MatrixFactorization(**options)
