import numpy as np
import pandas as pd
import pytest

from recsys.evaluation.hybrid_tuning import (
    RequestScores,
    blended_scores,
    ndcg_per_request,
    score_requests,
)
from recsys.evaluation.metrics import ndcg_at_k
from recsys.evaluation.rolling import eligible_ranking, make_rolling_steps
from recsys.models.bias import BiasBaseline
from recsys.models.calibration import PlattCalibrator, calibration_error, fit_platt, sigmoid
from recsys.models.content import ContentRecommender
from recsys.models.hybrid import (
    COMPONENTS,
    HybridComponents,
    HybridRecommender,
    HybridWeights,
)
from recsys.models.mf import MatrixFactorization
from recsys.models.popularity import PopularityRecommender

DAY = 86_400
FILMS = [10, 11, 12, 13, 14]  # 14 is new: it never has a rating in the history
USER = 98  # likes film 10, rated 12, has not seen 11 and 13
CALIBRATORS = {name: PlattCalibrator(1.0, -2.0) for name in COMPONENTS}
CALIBRATORS["content_new"] = PlattCalibrator(1.0, 0.0)


def history(num_users=30, seed=0):
    rng = np.random.default_rng(seed)
    rows = [
        (user, film, float(rng.integers(2, 11)) / 2, int(rng.integers(0, 300)) * DAY)
        for user in range(1, num_users + 1)
        for film in FILMS[:4]
        if rng.random() < 0.7
    ]
    rows += [(USER, 10, 5.0, 0), (USER, 12, 2.0, 0)]
    rows.append((99, 10, 1.0, 0))  # known user with no liked film
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])


def components(vectors=None):
    if vectors is None:
        vectors = pd.DataFrame(np.random.default_rng(1).random((5, 3)), index=FILMS)
    return HybridComponents(
        MatrixFactorization(n_factors=2, solver="als", max_epochs=20, min_epochs=5, factor_reg=0.1),
        BiasBaseline(),
        ContentRecommender(vectors, PopularityRecommender(4.0), 4.0),
        PopularityRecommender(4.0),
    )


def hybrid(**weights):
    model = HybridRecommender(components(), CALIBRATORS, HybridWeights(**weights))
    model.fit(history())
    return model


# ------------------------------------------------------------------------------ calibration
def test_platt_recovers_the_true_curve():
    rng = np.random.default_rng(0)
    z = rng.normal(size=100_000)
    curve = fit_platt(z, rng.random(len(z)) < sigmoid(0.8 * z - 1.5))
    assert curve.slope == pytest.approx(0.8, abs=0.03)
    assert curve.intercept == pytest.approx(-1.5, abs=0.03)


def test_platt_gives_a_useless_score_no_slope_and_the_base_rate():
    rng = np.random.default_rng(0)
    liked = rng.random(50_000) < 0.1
    curve = fit_platt(rng.normal(size=50_000), liked)
    assert abs(curve.slope) < 0.05
    assert curve(0.0) == pytest.approx(liked.mean(), abs=0.001)


def test_platt_needs_both_outcomes():
    with pytest.raises(ValueError, match="both"):
        fit_platt(np.array([0.0, 1.0]), np.array([True, True]))


def test_calibration_error_is_the_gap_between_predicted_and_observed():
    liked = np.array([True, False] * 50)
    assert calibration_error(np.full(100, 0.5), liked, bins=5) == pytest.approx(0.0)
    assert calibration_error(np.full(100, 0.8), liked, bins=5) == pytest.approx(0.3)


# ---------------------------------------------------------------------------- normalization
def test_new_films_do_not_change_anyone_elses_normalized_score():
    vectors = pd.DataFrame(np.random.default_rng(1).random((5, 3)), index=FILMS)
    changed = vectors.copy()
    changed.loc[14] = [9.0, 0.0, 0.0]
    scores = []
    for table in (vectors, changed):
        model = components(table)
        model.fit(history())
        scores.append(model.normalized_scores(USER))
    np.testing.assert_allclose(scores[0]["content"][:4], scores[1]["content"][:4])
    assert scores[0]["content"][4] != scores[1]["content"][4]
    assert scores[0]["mf"][:4].mean() == pytest.approx(0)
    assert scores[0]["mf"][:4].std() == pytest.approx(1)


# ------------------------------------------------------------------------------------ blend
def test_contributions_add_up_to_the_score_and_match_the_formula():
    model = hybrid(cf_weight=0.7, item_prior=10, user_prior=5)
    parts = model.contributions(USER)
    top = model.recommend(USER, 5)
    for item in top:
        assert parts.loc[item.movie_id].sum() == pytest.approx(item.score)
    z = model.components.normalized_scores(USER)
    n_item, n_user = model.components.item_counts[0], model.components.user_counts[USER]
    r, w = n_item / (n_item + 10), n_user / (n_user + 5)
    assert parts.loc[10, "mf"] == pytest.approx(r * 0.7 * w * sigmoid(z["mf"][0] - 2))
    assert parts.loc[10, "bias"] == pytest.approx(r * 0.7 * (1 - w) * sigmoid(z["bias"][0] - 2))
    assert parts.loc[10, "content"] == pytest.approx(r * 0.3 * sigmoid(z["content"][0] - 2))
    assert parts.loc[10, "content_new"] == pytest.approx((1 - r) * sigmoid(z["content"][0]))


def test_new_film_is_scored_by_content_only():
    parts = hybrid(cf_weight=0.7, item_prior=10).contributions(USER).loc[14]
    assert parts["content_new"] > 0
    assert parts.drop("content_new").sum() == 0


def test_fixed_hybrid_at_the_extremes_is_mf_or_content():
    model = hybrid(cf_weight=1.0)
    ranked = [i.movie_id for i in model.recommend(USER, 5) if i.movie_id != 14]
    assert ranked == [i.movie_id for i in model.components.mf.recommend(USER, 5)]
    model = hybrid(cf_weight=0.0)
    content = [i.movie_id for i in model.components.content.recommend(USER, 5) if i.movie_id != 14]
    assert [i.movie_id for i in model.recommend(USER, 5) if i.movie_id != 14] == content


def test_a_film_moves_from_content_to_cf_as_ratings_arrive():
    shares = []
    for prior in (1000, 10, 0):
        parts = hybrid(cf_weight=1.0, item_prior=prior).contributions(USER).loc[10]
        shares.append(parts["mf"] / parts.sum())
    assert shares[0] < shares[1] < shares[2] == 1.0


def test_fallbacks_for_users_without_a_profile_or_without_history():
    model = hybrid(cf_weight=0.5)
    no_profile = model.contributions(99)
    assert "popularity" in no_profile and "content" not in no_profile
    new_user = model.contributions(12345)
    assert set(new_user) == {"bias", "content_new"}
    rated = [i.movie_id for i in model.recommend(12345, 5) if i.movie_id != 14]
    assert rated == [i.movie_id for i in model.components.bias.recommend(12345, 5)]


@pytest.mark.parametrize("calibrated", [True, False])
@pytest.mark.parametrize("new_films", ["own", "shared", "constant"])
def test_every_variant_ranks_all_unseen_films_with_finite_scores(calibrated, new_films):
    model = hybrid(
        cf_weight=0.5, item_prior=5, user_prior=5, calibrated=calibrated, new_films=new_films
    )
    seen = history().groupby("user_id")["movie_id"].agg(set)
    for user_id in (1, 2, 99, 12345):
        ranked = [i.movie_id for i in model.recommend(user_id, 10)]
        assert set(ranked) == set(FILMS) - seen.get(user_id, set())


def test_invalid_weights_are_rejected():
    for options in ({"cf_weight": 1.5}, {"cf_weight": 0.5, "item_prior": -1},
                    {"cf_weight": 0.5, "new_films": "best"}):  # fmt: skip
        with pytest.raises(ValueError):
            HybridWeights(**options)


# ----------------------------------------------------------------------------------- tuning
def test_tuning_arrays_give_the_same_ndcg_as_the_recommender():
    # The grid search never calls recommend(): it must still score exactly what it would rank.
    late = history(seed=3).assign(timestamp=lambda t: 400 * DAY + t["timestamp"] // 30)
    table = pd.concat([history(), late]).drop_duplicates(["user_id", "movie_id"])
    table = pd.concat([table, pd.DataFrame([(2, 14, 5.0, 405 * DAY + 60)], columns=table.columns)])
    releases = pd.Series(pd.to_datetime([0, 0, 0, 0, 405], unit="D"), index=FILMS)
    steps = make_rolling_steps(table, releases, "1971-02-01", "1971-03-01", 1, 1, 4.0)
    model = HybridRecommender(components(), CALIBRATORS, HybridWeights(0.6, 10, 5))
    model.fit(steps[0].history)
    scores = score_requests(model.components, steps[0], releases)
    scores = RequestScores.concatenate([scores])
    fast = ndcg_per_request(blended_scores(scores, CALIBRATORS, model.weights), scores, 3)
    slow = [
        ndcg_at_k(
            eligible_ranking([i.movie_id for i in model.recommend(r.user_id, 9)], r, releases),
            r.liked,
            3,
        )
        for r in steps[0].requests
    ]
    assert len(slow) > 3
    np.testing.assert_allclose(fast, slow)
