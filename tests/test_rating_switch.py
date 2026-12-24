"""The switch from favorites to star ratings: what counts, when it happens, how it is judged."""

import numpy as np
import pytest
from serving_world import RATED, make_artifact, title_id

from recsys.evaluation import explicit_ratings as er
from recsys.evaluation import rating_switch as rs
from recsys.pipeline import load_config
from recsys.serving.scorer import HybridScorer

LEVELS = er.Levels(like=4.0, dislike=2.5, favorite=4.5, mean_liked=4.4, mean_disliked=1.9)


@pytest.fixture(scope="module")
def scorer() -> HybridScorer:
    return HybridScorer(make_artifact())


def stars_of(*rows: dict[int, float]) -> np.ndarray:
    out = np.full((len(rows), RATED), np.nan)
    for user, stars in enumerate(rows):
        for film, value in stars.items():
            out[user, film] = value
    return out


def test_weights():
    n = np.array([0, 9, 10, 20, 30])
    policies = load_config("experiments/rating_switch")["policies"]
    weights = {name: rs.rating_weight(rule, n).tolist() for name, rule in policies.items()}
    assert weights == {
        "favorites": [0, 0, 0, 0, 0], "ratings": [1, 1, 1, 1, 1], "hard_10": [0, 0, 1, 1, 1],
        "hard_20": [0, 0, 0, 1, 1], "soft_20": [0, 0.45, 0.5, 1, 1],
    }  # fmt: skip
    with pytest.raises(ValueError):
        rs.rating_weight({"kind": "other"}, n)


def test_only_titles_with_a_film_vector_count(scorer):
    # Rows 12 and up have no ratings in training: new films and series.
    rated = [title_id(row) for row in (0, 1, 2, 12, 13, 17)] + ["tt9999999", title_id(0)]
    assert rs.count_usable(scorer, rated) == 3


def test_the_ends_of_the_blend_are_the_two_lists(scorer):
    stars = stars_of({0: 5, 3: 2, 6: 4.5}, {1: 3, 2: 1})  # the second visitor has no favorite
    shown = ~np.isnan(stars)
    liked, rated = er.favorites(stars, LEVELS), er.ratings(stars, LEVELS)
    a, b = rs.probabilities(scorer, liked), rs.probabilities(scorer, rated)
    for weight, evidence in ((0.0, liked), (1.0, rated)):
        mixed = rs.blend(a, b, np.full(2, weight))
        expected = er.top_k(er.hybrid_scores(scorer, evidence), shown, 5)
        assert (er.top_k(mixed, shown, 5) == expected).all()
    assert ((a > 0) & (a < 1)).all()  # also without a favorite: a probability, not stars


def test_at_most_keeps_the_highest_liked():
    kept = rs.at_most(stars_of({0: 5, 1: 4, 2: 4.5, 3: 2}, {4: 3}), 2, 4, np.random.default_rng(0))
    assert np.flatnonzero(~np.isnan(kept[0])).tolist() == [0, 2]
    assert np.isnan(kept[1]).all()


def test_replaced_titles_ignores_the_title_that_was_just_rated():
    scores = -np.arange(8.0)[None, :]
    nothing = np.zeros((1, 8), bool)
    rated = nothing.copy()
    rated[0, 0] = True
    assert rs.replaced_titles(scores, scores, nothing, rated, 3).tolist() == [0]
    other = scores.copy()
    other[0, 7] = 1  # film 7 enters: one of three is new
    assert rs.replaced_titles(scores, other, nothing, rated, 3)[0] == pytest.approx(1)


def judged(gain=0.02, low=0.01, years=((200, 0.02, 0.03),) * 3, replaced=0.5, short=0.0, p=0.001):
    cell = {
        "ndcg": {"difference": gain, "interval": [low, gain + 0.01]},
        "personalization": {"difference": 0.1, "interval": [0.05, 0.2]},
        "shared": {"interval": [-0.2, -0.1]}, "disliked": {"difference": 0.0},
        "against_shuffled": {"interval": [0.01, 0.02]},
    }  # fmt: skip
    windows = {
        str(i): {"visitors": n, "difference": gap, "interval": [-1, high]}
        for i, (n, gap, high) in enumerate(years)
    }
    rules = load_config("experiments/rating_switch")
    return rs.judge_policy(cell, {"3": short}, windows, replaced, p, rules)


def test_every_window_rule_can_reject():
    assert judged()["passes_more_accurate"]
    assert not judged(years=((200, 0.02, 0.03),) * 2 + ((90, 0.02, 0.03),))["passes_more_accurate"]
    one_bad_year = ((200, 0.02, 0.03),) * 3 + ((200, -0.02, -0.001),)
    result = judged(years=one_bad_year)
    assert result["both_routes"]["windows_agree"] and not result["both_routes"]["no_window_worse"]
    assert not result["passes_more_accurate"] and not result["passes_more_personal"]
    split = ((200, 0.02, 0.03),) * 2 + ((200, -0.001, 0.01),) * 2
    assert not judged(years=split)["both_routes"]["windows_agree"]


def test_the_other_rules():
    assert not judged(replaced=1.2)["passes_more_accurate"]
    assert not judged(short=-0.006)["passes_more_accurate"]
    assert not judged(p=0.06)["passes_more_accurate"]
    equal = judged(gain=0.002, low=-0.003, p=0.5)
    assert equal["passes_more_personal"] and not equal["passes_more_accurate"]


def test_no_window_reaches_data_that_was_already_used():
    config = load_config("experiments/rating_switch")
    used = load_config("experiments/explicit_ratings")["windows"]
    first = min(start for stage in used.values() for start, _ in stage)
    assert config["data_end"] <= first
    assert all(start < end <= config["data_end"] for start, end in config["windows"])
