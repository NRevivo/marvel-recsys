import numpy as np
import pandas as pd
import pytest

from recsys.models.bias import BiasBaseline


def make_ratings(rows: list[tuple[int, int, float]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating"]).assign(timestamp=0)


# μ = 3.0. Film 10 is loved (5, 5), film 11 is disliked (1, 1). User 1 rates both films high
# relative to the others; user 2 rates both lower.
RATINGS = make_ratings(
    [
        (1, 10, 5.0), (2, 10, 5.0),
        (1, 11, 2.0), (2, 11, 0.0),
    ]
)  # fmt: skip


def test_biases_without_regularization_are_plain_averages():
    model = BiasBaseline(item_reg=0, user_reg=0)
    model.fit(RATINGS)

    assert model.global_mean == 3.0
    # b_10 = mean(5-3, 5-3) = 2; b_11 = mean(2-3, 0-3) = -2.
    assert model.item_bias.to_dict() == {10: 2.0, 11: -2.0}
    # User 1 residuals: 5-3-2 = 0 and 2-3+2 = 1 -> b_1 = 0.5. User 2: 0 and -1 -> -0.5.
    assert model.user_bias.to_dict() == {1: 0.5, 2: -0.5}


def test_regularization_pulls_biases_toward_zero():
    # b_10 = (2 + 2) / (2 + 2) = 1 instead of 2: half the evidence, half the bias.
    model = BiasBaseline(item_reg=2, user_reg=0)
    model.fit(RATINGS)
    assert model.item_bias[10] == pytest.approx(1.0)


def test_predict_adds_the_three_parts_and_uses_0_for_unknowns():
    model = BiasBaseline(item_reg=0, user_reg=0)
    model.fit(RATINGS)

    predicted = model.predict(pd.Series([1, 1, 99]), pd.Series([10, 77, 11]))

    # 3 + 0.5 + 2 | unknown film: 3 + 0.5 | unknown user: 3 - 2.
    assert predicted.tolist() == pytest.approx([5.5, 3.5, 1.0])


def test_ranking_follows_film_bias_and_skips_seen_films():
    ratings = make_ratings([(1, 10, 5.0), (2, 11, 1.0), (2, 12, 3.0)])
    model = BiasBaseline(item_reg=0, user_reg=0)
    model.fit(ratings)

    assert [item.movie_id for item in model.recommend(user_id=99, k=3)] == [10, 12, 11]
    assert [item.movie_id for item in model.recommend(user_id=2, k=3)] == [10]


# Unbalanced data so one pass and the joint minimum differ: user 1 is generous and rates
# film 10 often; user 3 is harsh.
UNBALANCED = make_ratings(
    [
        (1, 10, 5.0), (1, 11, 4.5), (1, 12, 4.0),
        (2, 10, 4.0), (2, 11, 3.0),
        (3, 11, 1.5), (3, 12, 1.0),
    ]
)  # fmt: skip


def exact_ridge_biases(ratings: pd.DataFrame, item_reg: float, user_reg: float) -> np.ndarray:
    """Joint minimum of J(b) from the normal equations (X^T X + Λ) b = X^T (r - μ)."""
    users = sorted(ratings["user_id"].unique())
    items = sorted(ratings["movie_id"].unique())
    x = np.zeros((len(ratings), len(users) + len(items)))
    for row, (u, i) in enumerate(zip(ratings["user_id"], ratings["movie_id"], strict=True)):
        x[row, users.index(u)] = 1
        x[row, len(users) + items.index(i)] = 1
    penalty = np.diag([user_reg] * len(users) + [item_reg] * len(items))
    target = ratings["rating"].to_numpy() - ratings["rating"].mean()
    return np.linalg.solve(x.T @ x + penalty, x.T @ target)


def test_alternating_reaches_the_joint_minimum():
    model = BiasBaseline(item_reg=1.0, user_reg=2.0, method="alternating", tolerance=1e-10)
    model.fit(UNBALANCED)

    exact = exact_ridge_biases(UNBALANCED, item_reg=1.0, user_reg=2.0)
    found = np.concatenate([model.user_bias.sort_index(), model.item_bias.sort_index()])
    assert found == pytest.approx(exact, abs=1e-6)
    assert model.num_iterations < model.max_iterations


def test_one_pass_is_an_approximation_with_a_higher_objective():
    one_pass = BiasBaseline(item_reg=1.0, user_reg=2.0, method="one_pass")
    alternating = BiasBaseline(item_reg=1.0, user_reg=2.0, method="alternating")
    one_pass.fit(UNBALANCED)
    alternating.fit(UNBALANCED)

    assert one_pass.num_iterations == 1
    assert one_pass.objective(UNBALANCED) > alternating.objective(UNBALANCED)


def test_unknown_method_is_rejected():
    with pytest.raises(ValueError, match="method"):
        BiasBaseline(method="sgd")


def test_user_bias_changes_predictions_but_not_the_order():
    model = BiasBaseline(item_reg=0, user_reg=0)
    model.fit(UNBALANCED)
    candidates = pd.Series([10, 11, 12])

    generous = model.predict(pd.Series([1, 1, 1]), candidates)
    harsh = model.predict(pd.Series([3, 3, 3]), candidates)

    assert not np.allclose(generous, harsh)
    assert np.argsort(-generous).tolist() == np.argsort(-harsh).tolist()
    assert generous - harsh == pytest.approx([generous[0] - harsh[0]] * 3)
