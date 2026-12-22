import numpy as np
import pandas as pd
import pytest
import torch

from recsys.models.mf import MatrixFactorization
from recsys.models.torch_mf import TorchMF, bpr_objective, mse_objective

DAY = 86_400


def low_rank_ratings(n_users=30, n_items=10, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    matrix = 3.0 + rng.normal(0, 0.8, (n_users, 2)) @ rng.normal(0, 0.8, (n_items, 2)).T
    users, items = np.meshgrid(np.arange(n_users), np.arange(n_items), indexing="ij")
    return pd.DataFrame(
        {
            "user_id": users.ravel() + 1,
            "movie_id": items.ravel() + 100,
            "rating": matrix.ravel(),
            "timestamp": 1_000 * DAY + items.ravel() * DAY,
        }
    )


def test_autograd_gradient_equals_the_hand_derived_numpy_gradient():
    ratings = low_rank_ratings(n_users=6, n_items=5)
    numpy_model = MatrixFactorization(
        n_factors=3, factor_reg=0.3, bias_reg=0.2, max_epochs=1, min_epochs=1, seed=1
    )
    numpy_model.fit(ratings)
    users = numpy_model.user_ids.get_indexer(ratings["user_id"])
    items = numpy_model.movie_ids.get_indexer(ratings["movie_id"])
    values = ratings["rating"].to_numpy()
    params = {
        name: torch.tensor(getattr(numpy_model, name), requires_grad=True)
        for name in ["user_factors", "item_factors", "user_bias", "item_bias"]
    }
    loss = mse_objective(
        params,
        torch.as_tensor(users),
        torch.as_tensor(items),
        torch.as_tensor(values.copy()),
        numpy_model.global_mean,
        0.3,
        0.2,
    )
    loss.backward()
    assert float(loss.detach()) == pytest.approx(numpy_model.objective(ratings))
    hand = numpy_model.summed_gradients(users, items, values)
    names = ["user_bias", "item_bias", "user_factors", "item_factors"]
    for name, gradient in zip(names, hand, strict=True):
        np.testing.assert_allclose(params[name].grad.numpy(), gradient / len(values), atol=1e-12)


def test_bpr_loss_is_log_2_for_a_tie_and_falls_when_the_order_is_right():
    params = {
        "user_factors": torch.tensor([[1.0, 0.0]], dtype=torch.float64),
        "item_factors": torch.tensor([[0.0, 0.0], [0.0, 0.0]], dtype=torch.float64),
        "item_bias": torch.tensor([0.0, 0.0], dtype=torch.float64),
    }
    user, pos, neg = torch.tensor([0]), torch.tensor([0]), torch.tensor([1])
    assert float(bpr_objective(params, user, pos, neg, 0.0, 0.0)) == pytest.approx(np.log(2))
    params["item_bias"] = torch.tensor([2.0, 0.0], dtype=torch.float64)
    assert float(bpr_objective(params, user, pos, neg, 0.0, 0.0)) == pytest.approx(
        np.log1p(np.exp(-2.0))
    )


def test_mse_model_learns_low_rank_ratings():
    model = TorchMF(
        loss="mse",
        n_factors=2,
        factor_reg=0.0,
        bias_reg=0.0,
        batch_size=32,
        learning_rate=0.05,
        max_epochs=300,
        tolerance=1e-6,
        seed=0,
    )
    ratings = low_rank_ratings()
    model.fit(ratings)
    error = ratings["rating"].to_numpy() - model.predict(ratings["user_id"], ratings["movie_id"])
    assert np.sqrt(np.mean(error**2)) < 0.1


def test_training_keeps_going_while_the_loss_improves():
    # Regression: the first epoch must count as progress (best starts at +inf), otherwise
    # every run stops at min_epochs.
    model = TorchMF(
        loss="mse",
        n_factors=2,
        learning_rate=0.01,
        max_epochs=40,
        min_epochs=3,
        patience=3,
        tolerance=1e-6,
        seed=0,
    )
    model.fit(low_rank_ratings())
    assert len(model.history) > 3
    objectives = [entry["objective"] for entry in model.history]
    assert objectives[-1] < objectives[0]


def test_each_plateau_halves_the_learning_rate_before_stopping():
    model = TorchMF(
        loss="mse",
        n_factors=2,
        learning_rate=0.04,
        max_epochs=100,
        min_epochs=1,
        patience=2,
        tolerance=1.0,
        max_decays=2,
        seed=0,
    )
    model.fit(low_rank_ratings())
    assert [entry["learning_rate"] for entry in model.history] == [0.04] * 2 + [0.02] * 2 + [
        0.01
    ] * 2
    assert model.converged


def test_same_seed_gives_the_same_model():
    ratings = low_rank_ratings().sample(frac=0.6, random_state=0)
    a, b = (TorchMF(loss="bpr", n_factors=2, max_epochs=3, min_epochs=1, seed=5) for _ in "ab")
    a.fit(ratings)
    b.fit(ratings)
    np.testing.assert_array_equal(a.item_factors, b.item_factors)


def test_negatives_are_released_by_the_rating_time_and_never_rated():
    # Film 100 is released on day 0, film 101 on day 10, film 102 on day 20, 103 on day 30.
    releases = pd.Series(pd.to_datetime([0, 10, 20, 30], unit="D"), index=[100, 101, 102, 103])
    ratings = pd.DataFrame(
        {
            "user_id": [1, 1, 2, 2],
            "movie_id": [100, 102, 103, 101],
            "rating": [5.0, 4.0, 4.0, 3.0],
            # user 1 rates 100 on day 12: only 100 and 101 existed, 100 is rated -> 101.
            "timestamp": [12 * DAY, 25 * DAY, 31 * DAY, 31 * DAY],
        }
    )
    model = TorchMF(loss="bpr", n_factors=2, max_epochs=1, min_epochs=1, release_dates=releases)
    model.fit(ratings)
    data = model._bpr_positives(
        ratings,
        model.user_ids.get_indexer(ratings["user_id"]),
        model.movie_ids.get_indexer(ratings["movie_id"]),
    )
    rng = np.random.default_rng(0)
    for _ in range(50):
        users, positives, negatives = model._bpr_triples(*data, rng)
        movie = model.movie_ids.to_numpy()
        pairs = set(zip(model.user_ids[users], movie[positives], movie[negatives], strict=True))
        for user_id, positive, negative in pairs:
            rated = set(ratings.loc[ratings.user_id == user_id, "movie_id"])
            time = ratings.loc[
                (ratings.user_id == user_id) & (ratings.movie_id == positive), "timestamp"
            ].item()
            assert negative not in rated
            assert releases[negative] <= pd.Timestamp(time, unit="s")
        # user 1 on day 12 can only get 101 as a negative
        assert all(n == 101 for u, p, n in pairs if (u, p) == (1, 100))


def test_positive_with_no_valid_negative_is_dropped():
    releases = pd.Series(pd.to_datetime([0, 10], unit="D"), index=[100, 101])
    ratings = pd.DataFrame(
        {
            "user_id": [1, 1],
            "movie_id": [100, 101],
            "rating": [5.0, 5.0],
            "timestamp": [11 * DAY, 12 * DAY],
        }
    )
    model = TorchMF(loss="bpr", n_factors=2, max_epochs=1, min_epochs=1, release_dates=releases)
    with pytest.raises(ValueError, match="No BPR triple"):
        model.fit(ratings)  # the only user rated every film that existed
    model.fit(pd.concat([ratings, ratings.iloc[:1].assign(user_id=2)]))
    assert model.num_triples_dropped == 2  # user 1's two positives; user 2 keeps one


def test_bpr_model_has_no_rating_prediction_and_ranks_unseen_warm_films():
    model = TorchMF(loss="bpr", n_factors=2, max_epochs=3, min_epochs=1, seed=0)
    ratings = low_rank_ratings().sample(frac=0.6, random_state=0)
    ratings = ratings.query("~(user_id == 1 and movie_id in [100, 101])")
    model.fit(ratings)
    with pytest.raises(ValueError, match="BPR"):
        model.predict(ratings["user_id"], ratings["movie_id"])
    seen = set(ratings.loc[ratings.user_id == 1, "movie_id"])
    recommended = [item.movie_id for item in model.recommend(1, 10)]
    assert set(recommended) == set(model.movie_ids) - seen
    assert {100, 101} <= set(recommended)


@pytest.mark.parametrize("options", [{"loss": "hinge"}, {"n_factors": 0}, {"min_epochs": 0}])
def test_invalid_options_are_rejected(options):
    with pytest.raises(ValueError):
        TorchMF(**options)
