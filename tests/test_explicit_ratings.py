"""The ratings experiment: same input for every arm, the served numbers for the baseline."""

import numpy as np
import pytest
from serving_world import RATED, make_artifact, title_id

from recsys.evaluation import explicit_ratings as er
from recsys.serving.scorer import HybridScorer

LEVELS = er.Levels(like=4.0, dislike=2.5, favorite=4.5, mean_liked=4.4, mean_disliked=1.9)


@pytest.fixture(scope="module")
def scorer() -> HybridScorer:
    return HybridScorer(make_artifact())


def table(*rows: dict[int, float]) -> np.ndarray:
    out = np.full((len(rows), RATED), np.nan)
    for user, stars in enumerate(rows):
        for film, value in stars.items():
            out[user, film] = value
    return out


def test_the_baseline_is_the_served_list(scorer):
    """Liked titles are the picks, the others are `hidden`: exactly what the app sends."""
    stars = table({0: 5, 3: 4, 7: 1}, {2: 4.5}, {1: 4, 4: 4, 5: 4, 9: 3})
    scores = er.hybrid_scores(scorer, er.favorites(stars, LEVELS))
    lists = er.top_k(scores, ~np.isnan(stars), 5)
    for user in range(len(stars)):
        liked = [title_id(i) for i in np.flatnonzero(stars[user] >= 4)]
        rest = [title_id(i) for i in np.flatnonzero(stars[user] < 4)]
        served = scorer.recommend(liked, 5, hidden=rest).ranked
        assert [title_id(i) for i in lists[user]] == [t.title_id for t in served]
        np.testing.assert_allclose(scores[user, lists[user]], [t.score for t in served])


def test_no_usable_title_gives_the_bias_list(scorer):
    stars = table({7: 1, 8: 3})
    lists = er.top_k(er.hybrid_scores(scorer, er.favorites(stars, LEVELS)), ~np.isnan(stars), 5)
    served = scorer.recommend([], 5, hidden=[title_id(7), title_id(8)]).ranked
    assert [title_id(i) for i in lists[0]] == [t.title_id for t in served]


def test_fold_in_uses_the_real_stars_and_the_weights(scorer):
    stars = table({0: 5, 3: 2.5, 6: 4})
    vector, _ = scorer.fold_in(np.array([0, 3, 6]), np.array([5, 2.5, 4]))
    expected = scorer.artifact.item_factors @ vector
    np.testing.assert_allclose(er.fold_in(scorer, er.ratings(stars, LEVELS))[0], expected)
    # Weight 2 on the favorite is the same as entering it twice.
    vector, _ = scorer.fold_in(np.array([0, 0, 3, 6]), np.array([5, 5, 2.5, 4]))
    twice = er.fold_in(scorer, er.combined(stars, LEVELS, weight=2))[0]
    np.testing.assert_allclose(twice, scorer.artifact.item_factors @ vector)


def test_what_every_arm_uses():
    stars = table({0: 5, 1: 4, 2: 3, 3: 2})
    used = lambda e: np.flatnonzero(e.mf_weight[0]).tolist()  # noqa: E731
    assert used(er.favorites(stars, LEVELS)) == [0, 1]
    assert er.favorites(stars, LEVELS).mf_stars[0, :2].tolist() == [5, 5]
    assert er.liked_real(stars, LEVELS).mf_stars[0, :2].tolist() == [5, 4]
    assert used(er.ratings(stars, LEVELS)) == [0, 1, 2, 3]
    signs = er.posneg(stars, LEVELS, beta=0.5)
    assert used(signs) == [0, 1, 3]
    assert signs.mf_stars[0, [0, 1, 3]].tolist() == [4.4, 4.4, 1.9]
    assert signs.content_weight[0, :4].tolist() == [0.5, 0.5, 0, -0.5]
    assert er.combined(stars, LEVELS, weight=3).mf_weight[0, :4].tolist() == [3, 1, 1, 1]


def test_revealed_titles_are_nested_and_rated():
    past = np.where(np.random.default_rng(1).random((30, RATED)) < 0.5, 3.0, np.nan)
    shown = er.reveal(past, [1, 3, 5], np.random.default_rng(0))
    count = (~np.isnan(past)).sum(axis=1)
    for h, mask in shown.items():
        assert (mask.sum(axis=1) == np.where(count >= h, h, 0)).all()
        assert not (mask & np.isnan(past)).any()
    full = count >= 5
    assert not (shown[1] & ~shown[3])[full].any() and not (shown[3] & ~shown[5])[full].any()


def test_shuffling_keeps_each_users_stars_and_titles():
    stars = table({0: 5, 1: 4, 2: 1, 3: 2}, {5: 3})
    out = er.shuffle_stars(stars, ~np.isnan(stars), np.random.default_rng(0))
    assert (np.isnan(out) == np.isnan(stars)).all()
    assert sorted(out[0, :4]) == [1, 2, 4, 5] and out[1, 5] == 3


def test_judging_hides_everything_rated_before():
    past = table({0: 5, 1: 1})
    later = table({2: 5, 3: 2, 4: 4})
    visitors = er.Visitors(np.array([7]), past, later)
    scores = -np.arange(RATED, dtype=float)[None, :]  # film 0 first
    shown = table({0: 5}) == 5
    result = er.judge(visitors, scores, shown, like=4, k=2)  # the list is films 2, 3
    assert result["recall"].tolist() == [0.5]
    assert result["ndcg"][0] == pytest.approx(1 / (1 + 1 / np.log2(3)))
    # The shown list still holds film 1, which the visitor had rated 1 star.
    opinions = er.known_opinions(visitors, er.top_k(scores, shown, 3), dislike=2.5)
    assert (opinions["known"][0], opinions["disliked"][0]) == (3, 2)


def test_shared_titles():
    shared = er.shared_titles(np.array([[1, 2, 3, 4]]), np.array([[4, 3, 8, 9]]))
    assert shared.tolist() == [0.5]


def test_holm():
    adjusted = er.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adjusted == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_the_bootstrap_draws_users_not_rows():
    # Two windows of the same 200 users: the second row of a user is no new information.
    values = np.random.default_rng(0).normal(size=200)
    once = er.PairedBootstrap(np.arange(200), 4000, 0).mean(values)
    twice = er.PairedBootstrap(np.tile(np.arange(200), 2), 4000, 0).mean(np.tile(values, 2))
    np.testing.assert_allclose(once, twice, rtol=1e-5, atol=1e-7)
    assert once.std() == pytest.approx(values.std() / np.sqrt(200), rel=0.05)


def comparison(gain=0.0, low=-0.001, p=1.0, personal=0.0, shared_high=0.1, disliked=0.0):
    return {
        "ndcg": {"difference": gain, "interval": [low, gain + 0.01], "p": p},
        "personalization": {"difference": personal, "interval": [personal - 0.01, 1]},
        "shared": {"difference": -0.1, "interval": [-0.2, shared_high]},
        "disliked": {"difference": disliked, "interval": [0, 0]},
    }


CRITERIA = {
    "min_ndcg_gain": 0.01, "alpha": 0.05, "max_ndcg_loss": 0.005, "min_personalization_gain": 0.02,
    "max_short_loss": 0.005, "max_disliked_rise": 0.005,
}  # fmt: skip


def verdict(base, short=0.0, control_low=0.001):
    return er.judge_arms(
        {"x": base}, {"x": {"1": comparison(gain=short)}},
        {"x": comparison(low=control_low)}, CRITERIA,
    )["x"]  # fmt: skip


def test_the_rules():
    accurate = comparison(gain=0.02, low=0.01, p=0.001)
    assert verdict(accurate)["passes_more_accurate"]
    assert not verdict(accurate, short=-0.01)["passes_more_accurate"]
    assert not verdict(comparison(gain=0.02, low=0.01, p=0.001, disliked=0.01))[
        "passes_more_accurate"
    ]
    assert not verdict(comparison(gain=0.004, low=0.002, p=0.001))["passes_more_accurate"]
    personal = comparison(personal=0.05, shared_high=-0.05)
    assert verdict(personal)["passes_more_personal"]
    # Variety that random stars would give as well does not count.
    assert not verdict(personal, control_low=-0.001)["passes_more_personal"]
    assert not verdict(comparison(low=-0.01, personal=0.05, shared_high=-0.05))[
        "passes_more_personal"
    ]
