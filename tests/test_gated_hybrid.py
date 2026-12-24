import json
import sys

import numpy as np
import pandas as pd
import pytest
from test_hybrid import CALIBRATORS, FILMS, USER, components, history

from recsys.evaluation.rolling import clustered_bootstrap, clustered_difference
from recsys.models.calibration import PlattCalibrator
from recsys.models.gated_hybrid import Gate, GatedHybrid, gated_scores, trust
from recsys.models.hybrid import HybridRecommender, HybridWeights
from recsys.models.two_tower import TwoTowerRecommender
from recsys.pipeline import REPO_ROOT, load_config

sys.path.insert(0, str(REPO_ROOT / "scripts"))
from evaluate_gate import choose_gate, compare, judge, planned_gates  # noqa: E402

CURVE = PlattCalibrator(1.0, -1.0)


# ------------------------------------------------------------------------------------ the gate
def test_trust_edge_cases():
    with np.errstate(all="raise"):  # any 0/0 would be an error here
        assert trust(np.array([0, 1, 500]), 0).tolist() == [0, 1, 1]
        assert trust(np.array([0, 20, 60]), 20).tolist() == [0, 0.5, 0.75]
    assert trust(np.array([0, 3]), 1e-9) == pytest.approx([0, 1])  # c = 0 is the limit


@pytest.mark.parametrize("c_u", [0, 20])
@pytest.mark.parametrize("c_i", [0, 500])
def test_unknown_users_and_new_films_get_the_hybrid(c_u, c_i):
    gate = Gate(0.75, c_u, c_i)
    assert gate(np.array(0), np.array([0, 10, 9999])).tolist() == [0, 0, 0]
    g = gate(np.array(50), np.array([0, 10, 9999]))
    assert g[0] == 0 and 0 < g[1] <= g[2] <= 0.75


def test_gate_value_by_hand():
    assert Gate(0.6, 20, 500)(np.array(40), np.array(5000)) == pytest.approx(
        0.6 * 40 / 60 * 5000 / 5500
    )


def test_scores_by_hand_and_nan_free():
    hybrid, z = np.array([[0.2, 0.4]]), np.array([[1.0, 5.0]])
    total = gated_scores(hybrid, z, np.array([[8]]), np.array([[3, 0]]), CURVE, Gate(0.5))
    assert total[0] == pytest.approx([0.5 * 0.2 + 0.5 * 0.5, 0.4])


def test_bad_gates_are_refused():
    for bad in ((1.1, 0, 0), (0.5, -1, 0), (0.5, 0, -1)):
        with pytest.raises(ValueError):
            Gate(*bad)


# ----------------------------------------------------------------------------- the recommender
@pytest.fixture(scope="module")
def parts():
    dates = pd.Series(pd.to_datetime(["1970-01-01"] * 4 + ["1970-06-01"]), index=FILMS)
    hybrid = HybridRecommender(components(), CALIBRATORS, HybridWeights(0.8))
    tower = TwoTowerRecommender(dates, relevant_rating=4.0, dim=4, max_epochs=3, seed=0)
    GatedHybrid(hybrid, tower, CURVE, Gate(0.5)).fit(history())
    return hybrid, tower


def test_g_max_zero_is_the_fixed_hybrid(parts):
    hybrid, tower = parts
    gated = GatedHybrid(hybrid, tower, CURVE, Gate(0.0, 20, 500))
    for user in (USER, -1):
        assert gated.recommend(user, 5) == hybrid.recommend(user, 5)


def test_unknown_user_gets_the_hybrid_and_rated_films_are_left_out(parts):
    hybrid, tower = parts
    gated = GatedHybrid(hybrid, tower, CURVE, Gate(1.0))
    assert gated.recommend(-1, 5) == hybrid.recommend(-1, 5)
    assert {i.movie_id for i in gated.recommend(USER, 5)} == {11, 13, 14}


# ------------------------------------------------------------------------- choosing and judging
def test_the_grid_has_37_different_gates_and_every_form():
    config = load_config("experiments/gated_hybrid")
    gates = planned_gates(config["grid"])
    assert len(gates) == len(set(gates)) == 37
    assert {g.form for g in gates} == set(config["forms"])


def test_no_window_before_the_final_one_touches_validation_or_test():
    windows = load_config("rolling")["windows"]
    stages, evaluation = (
        load_config("experiments/gated_hybrid")["windows"],
        load_config("evaluation"),
    )
    ends = [windows[stages[s]]["end"] for s in ("selection", "confirmation", "regression")]
    assert ends == sorted(ends)
    assert pd.Timestamp(ends[-1]) <= pd.Timestamp(evaluation["validation_start"])
    assert windows[stages["final"]]["end"] <= str(evaluation["test_start"])


def test_the_simplest_form_within_one_error_is_chosen():
    rng, users = np.random.default_rng(0), np.arange(400)
    base = rng.random(400)
    forms = ["fixed", "constant", "user"]
    ndcg = {
        Gate(0.0): base,
        Gate(0.5): base + 0.1 + rng.normal(0, 0.1, 400),
        Gate(0.5, 20): base + 0.1 + rng.normal(0, 0.1, 400),
    }
    ndcg[Gate(0.5, 20)] += ndcg[Gate(0.5)].mean() - ndcg[Gate(0.5, 20)].mean() + 1e-4
    best, chosen = choose_gate(ndcg, users, forms)
    assert chosen == "constant" and best["user"] == Gate(0.5, 20)


def test_every_criterion_can_fail_alone():
    criteria = load_config("experiments/gated_hybrid")["criteria"]
    good = {"difference": 0.01, "standard_error": 0.003, "interval": (0.004, 0.016)}
    weak = {"difference": 0.005, "standard_error": 0.003, "interval": (-0.001, 0.011)}
    cold, picks = {"difference": -0.01}, {"difference": 0.0}

    def failed(*arguments):
        return [k for k, ok in judge(*arguments, criteria).items() if not ok]

    assert failed("user", good, good, cold, picks) == []
    assert failed("user", weak, good, cold, picks) == ["better than the fixed hybrid"]
    assert failed("user", good, weak, cold, picks) == ["better than a constant gate"]
    assert failed("constant", good, good, cold, picks) == ["better than a constant gate"]
    assert failed("user", good, good, {"difference": -0.03}, picks) == [
        "new films still recommended"
    ]
    assert failed("user", good, good, cold, {"difference": -0.001}) == ["not worse with few picks"]


# ---------------------------------------------------------------------------------- bootstrap
def test_bootstrap_agrees_with_the_clustered_standard_error():
    rng = np.random.default_rng(1)
    users = rng.integers(500, size=1500)
    d = rng.normal(0, 0.2, 500)[users] + rng.normal(0.02, 0.1, 1500)
    mean, error = clustered_difference(d, np.zeros(1500), users)
    low, high = clustered_bootstrap(d, np.ones(1500), users, resamples=4000)
    assert low == pytest.approx(mean - 1.96 * error, abs=0.15 * error)
    assert high == pytest.approx(mean + 1.96 * error, abs=0.15 * error)


def test_repeating_a_users_requests_does_not_shrink_the_interval():
    d, users = np.random.default_rng(2).normal(size=100), np.arange(100)
    once = clustered_bootstrap(d, np.ones(100), users, resamples=1000)
    many = clustered_bootstrap(np.tile(d, 5), np.ones(500), np.tile(users, 5), resamples=1000)
    assert many == pytest.approx(once)


def test_bootstrap_of_a_ratio_and_of_nothing():
    liked = np.array([1, 3, 2, 4])
    assert clustered_bootstrap(liked / 2, liked, np.arange(4)) == pytest.approx((0.5, 0.5))
    assert np.isnan(clustered_bootstrap(np.zeros(3), np.zeros(3), np.arange(3))).all()


def test_a_bucket_with_one_user_has_a_difference_but_no_interval():
    result = compare(np.array([0.5]), np.array([0.2]), np.array([7]))
    assert result["difference"] == pytest.approx(0.3)
    assert np.isnan(result["interval"]).all() and np.isnan(result["standard_error"])


def test_the_reported_experiment_follows_the_config_and_is_not_in_production():
    config = load_config("experiments/gated_hybrid")
    results = json.loads((REPO_ROOT / "reports/reference/gated_hybrid.json").read_text())
    reported = {Gate(r["g_max"], r["c_u"], r["c_i"]) for r in results["grid"]}
    assert reported == set(planned_gates(config["grid"]))
    assert results["verdict"] == "rejected at confirmation"
    assert not {"regression", "final"} & set(results)  # stopped at window B
    assert not any("gate" in key for key in load_config("hybrid"))
