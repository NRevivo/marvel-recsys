import numpy as np
import pandas as pd
import pytest
import torch

from recsys.models.two_tower import TwoTowerRecommender

DAY = 86_400
FILMS = [10, 20, 30, 40, 50, 60]
NEW = 60  # nobody rated it
RELEASE = pd.Series(
    pd.to_datetime(["2000-01-01"] * 4 + ["2010-01-01", "2012-01-01"]), index=FILMS, name="d"
)
FEATURES = pd.DataFrame(
    [[1, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [1, 0, 0], [0, 1, 0]],
    index=FILMS,
    columns=["a", "b", "unused"],
    dtype=float,
)
SMALL = dict(dim=4, batch_size=64, max_epochs=8, held_out_users=0.2, learning_rate=0.02)


def seconds(date):
    return int(pd.Timestamp(date).timestamp())


@pytest.fixture
def ratings():
    """Two tastes: even users like films 10, 20 (and 50), odd users like 30, 40."""
    rng = np.random.default_rng(0)
    rows = []
    for user in range(80):
        liked, other = ([10, 20, 50], 30) if user % 2 == 0 else ([30, 40], 10)
        start = seconds("2011-01-01") + user * DAY
        for n, film in enumerate(rng.permutation(liked)[:2]):
            rows.append((user, int(film), 5.0, start + n))
        rows.append((user, other, 2.0, start + 10))
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])


def make(**settings):
    return TwoTowerRecommender(RELEASE, **{**SMALL, **settings})


def fitted(ratings, **settings):
    model = make(**settings)
    model.fit(ratings)
    return model


def batch_of(model, ratings, user, film):
    row = ratings[(ratings.user_id == user) & (ratings.movie_id == film)].iloc[0]
    return model._batch(
        np.array([user]), np.array([model.row_of_movie[film]]), np.array([int(row.timestamp)])
    )


def test_the_target_film_is_not_in_the_history(ratings):
    model = make()
    model._load_history(ratings)
    user = 0
    liked = ratings[(ratings.user_id == user) & (ratings.rating >= 4)].movie_id.tolist()
    history, _, _ = batch_of(model, ratings, user, liked[0])
    rows = {model.row_of_movie[liked[1]], model.row_of_movie[30] + len(FILMS)}
    assert set(np.flatnonzero(history[0])) == rows
    # and the stored history is not damaged by it
    assert model._tokens[user].sum() == 3


def test_past_history_has_only_earlier_ratings(ratings):
    model = make(history="past")
    model._load_history(ratings)
    first, second = ratings[(ratings.user_id == 0) & (ratings.rating >= 4)].movie_id
    assert batch_of(model, ratings, 0, first)[0].sum() == 0
    history = batch_of(model, ratings, 0, second)[0]
    assert np.flatnonzero(history[0]).tolist() == [model.row_of_movie[first]]


def test_only_released_and_never_rated_films_compete(ratings):
    early = pd.DataFrame(
        [(0, 10, 5.0, seconds("2005-01-01")), (0, 20, 3.0, seconds("2005-01-02"))],
        columns=ratings.columns,
    )
    model = make()
    model._load_history(early)
    competes = batch_of(model, early, 0, 10)[2][0]
    # 20 was rated; 50 and 60 came out later; the target itself always competes.
    assert [m for m, c in zip(model.movie_ids, competes, strict=True) if c] == [10, 30, 40]


def test_age_groups(ratings):
    model = make(age_edges_days=[30, 365])
    now = np.array([[seconds("2010-01-01") + 30 * DAY]])
    ages = dict(zip(model.movie_ids, model._ages(now)[0], strict=True))
    assert ages[50] == 1  # exactly 30 days old: second group
    assert ages[60] == 0  # not released yet: counts as new
    assert ages[10] == 2


@pytest.mark.parametrize("settings", [{}, {"film_features": FEATURES}, {"hidden": 8}])
def test_learns_the_two_tastes(ratings, settings):
    model = fitted(ratings, max_epochs=40, **settings)
    likes_a = model.scores_from_history(liked=[10])
    likes_b = model.scores_from_history(liked=[30])
    row_20, row_40 = model.row_of_movie[20], model.row_of_movie[40]
    assert likes_a[row_20] - likes_a[row_40] > likes_b[row_20] - likes_b[row_40]
    assert model.history[-1]["objective"] < model.history[0]["objective"]


def test_recommend_leaves_out_rated_films_and_is_sorted(ratings):
    model = fitted(ratings, film_features=FEATURES, id_dropout=0.3)
    items = model.recommend(0, 10)
    assert {i.movie_id for i in items} == set(FILMS) - set(ratings[ratings.user_id == 0].movie_id)
    assert [i.score for i in items] == sorted((i.score for i in items), reverse=True)
    assert len(model.recommend(0, 2)) == 2


def test_unrated_films_need_features(ratings):
    assert NEW not in {i.movie_id for i in fitted(ratings).recommend(0, 10)}
    with_features = fitted(ratings, film_features=FEATURES)
    assert NEW in {i.movie_id for i in with_features.recommend(0, 10)}


def test_an_unrated_film_is_scored_without_its_random_id_vector(ratings):
    model = fitted(ratings, film_features=FEATURES)
    before = model.scores(0)
    with torch.no_grad():
        model.network.film_vectors[model.row_of_movie[NEW]] += 100
        model.network.film_bias[model.row_of_movie[NEW]] += 100
    np.testing.assert_array_equal(model.scores(0), before)


def test_picks_give_the_same_scores_as_the_same_history(ratings):
    model = fitted(ratings, film_features=FEATURES, hidden=8, dropout=0.2)
    own = ratings[ratings.user_id == 1]
    liked = own[own.rating >= 4].movie_id
    other = own[own.rating < 4].movie_id
    np.testing.assert_array_equal(model.scores(1), model.scores_from_history(liked, other))


def test_unknown_user_gets_every_film(ratings):
    model = fitted(ratings, film_features=FEATURES)
    assert len(model.recommend(-1, 10)) == len(FILMS)


def test_contributions_add_up(ratings):
    model = fitted(ratings, film_features=FEATURES, age_edges_days=[30, 365])
    parts = model.contributions(0)
    assert list(parts.columns) == ["taste", "film", "age"]
    np.testing.assert_allclose(parts.sum(axis=1), model.scores(0), rtol=1e-5)


def test_same_seed_same_model_and_best_epoch_is_kept(ratings):
    a = fitted(ratings, film_features=FEATURES, hidden=8, dropout=0.2, id_dropout=0.2)
    b = fitted(ratings, film_features=FEATURES, hidden=8, dropout=0.2, id_dropout=0.2)
    np.testing.assert_array_equal(a.scores(3), b.scores(3))
    losses = [h["held_out_loss"] for h in a.history]
    # Within the tolerance: a tiny improvement does not count as progress.
    assert losses[a.best_epoch - 1] <= min(losses) * (1 + 2 * a.tolerance)


def test_bad_settings_are_refused():
    with pytest.raises(ValueError, match="history"):
        make(history="future")
    with pytest.raises(ValueError, match="features"):
        make(id_dropout=0.5)
