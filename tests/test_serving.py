"""The artifact and the scorer, on a small model fitted here: 8 films, 40 users, 2 series."""

import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from recsys.export import build_artifact, load_training_history
from recsys.models.bias import BiasBaseline
from recsys.models.content import ContentRecommender
from recsys.models.hybrid import HybridComponents, HybridRecommender, HybridWeights
from recsys.models.mf import MatrixFactorization
from recsys.models.popularity import PopularityRecommender
from recsys.pipeline import (
    REPO_ROOT,
    load_calibrators,
    load_config,
    load_ratings_and_catalog,
    release_dates_by_movie_id,
    validation_data,
)
from recsys.serving.artifact import ArtifactError, load_artifact, save_artifact
from recsys.serving.scorer import HybridScorer, Scenario, UnknownTitleError

RATED = [10, 20, 30, 40, 50, 60]
NEW_FILMS = [70, 80]  # in MovieLens, no training ratings
SERIES = ["tt901", "tt902"]


def imdb(movie_id: int) -> str:
    return f"tt{movie_id:03d}"


@pytest.fixture(scope="module")
def world():
    rng = np.random.default_rng(0)
    rows = [
        (user, movie, float(rng.integers(1, 11)) / 2, 1_000_000 + user)
        for user in range(40)
        for movie in rng.choice(RATED, 4, replace=False)
    ]
    history = pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])
    films = RATED + NEW_FILMS
    catalog = pd.DataFrame(
        {
            "imdb_id": [*SERIES, *map(imdb, reversed(films))],  # not in row order on purpose
            "movie_id": pd.array([None, None, *reversed(films)], dtype="Int64"),
            "title": "A title",
            "kind": ["series"] * 2 + ["film"] * len(films),
            "imdb_rating": 7.0,
            "imdb_votes": 10,
        }
    )
    vectors = pd.DataFrame(rng.random((10, 5)), index=catalog["imdb_id"]).add_prefix("f")
    vectors.columns = vectors.columns.astype(str)
    film_vectors = vectors.loc[[imdb(m) for m in films]].set_axis(films)
    popularity = PopularityRecommender(4.0)
    components = HybridComponents(
        MatrixFactorization(n_factors=3, factor_reg=0.1, bias_reg=0.02, solver="als"),
        BiasBaseline(),
        ContentRecommender(film_vectors, PopularityRecommender(4.0), 4.0),
        popularity,
    )
    components.fit(history)
    artifact = build_artifact(components, history, catalog, vectors, "2021-07-01")
    config = load_config("hybrid")
    offline = HybridRecommender(
        components, load_calibrators(config), HybridWeights(**config["fixed"])
    )
    return history, offline, artifact


@pytest.fixture
def folder(world, tmp_path):
    save_artifact(world[2], tmp_path)
    return tmp_path


@pytest.fixture
def scorer(folder):
    return HybridScorer(load_artifact(folder))


# --------------------------------------------------------------------------------- parity
def test_same_scores_as_the_offline_hybrid_with_the_same_user_vector(world, scorer):
    history, offline, _ = world
    mf = offline.components.mf
    for user, own in history[history.rating >= 4].groupby("user_id"):
        liked = np.sort([RATED.index(m) for m in own.movie_id])
        served = scorer.score_parts(mf.user_factors[user], scorer.similarity(liked))
        table = offline.contributions(user).loc[RATED]
        np.testing.assert_allclose(served["mf"], table["mf"], atol=1e-12)
        np.testing.assert_allclose(served["content"], table["content"], atol=1e-12)


def test_fold_in_is_one_als_user_step(world, scorer):
    history, offline, _ = world
    mf = offline.components.mf
    own = history[history.user_id == 7]
    rows = np.array([RATED.index(m) for m in own.movie_id])
    target = own.rating.to_numpy() - mf.global_mean - mf.item_bias[rows]
    expected, bias = mf._solve_block(np.zeros(4, dtype=int), mf.item_factors[rows], target, 1)
    vector, user_bias = scorer.fold_in(rows, own.rating.to_numpy())
    np.testing.assert_allclose(vector, expected[0], atol=1e-12)
    assert user_bias == pytest.approx(bias[0], abs=1e-12)


def test_fold_in_minimizes_the_users_objective(scorer):
    """A second check that does not reuse the ALS code: any small step makes J_u larger."""
    rows, ratings = np.array([0, 2, 3]), np.array([5.0, 5.0, 2.0])
    artifact, penalty = scorer.artifact, np.array([0.1, 0.1, 0.1, 0.02])

    def objective(x):
        prediction = scorer.global_mean + artifact.mf_item_bias[rows] + x[3]
        error = ratings - prediction - artifact.item_factors[rows] @ x[:3]
        return (error**2).sum() + len(rows) * (penalty * x**2).sum()

    vector, bias = scorer.fold_in(rows, ratings)
    best = np.append(vector, bias)
    for step in np.vstack([np.eye(4), -np.eye(4)]) * 1e-3:
        assert objective(best + step) > objective(best)


# ----------------------------------------------------------------------------- cold start
def test_no_picks_gives_the_offline_list_of_an_unknown_user(world, scorer):
    result = scorer.recommend([], k=10)
    offline = [i for i in world[1].recommend(9999, 10) if i.movie_id in RATED]
    assert result.scenario is Scenario.NO_PICKS
    assert [r.title_id for r in result.ranked] == [imdb(i.movie_id) for i in offline]
    np.testing.assert_allclose([r.score for r in result.ranked], [i.score for i in offline])
    assert result.unrated == []  # nothing to be similar to


def test_rated_picks_use_taste_and_content(scorer):
    result = scorer.recommend([imdb(10), imdb(30)], k=10)
    assert result.scenario is Scenario.RATED_ONLY
    assert set(result.ranked[0].parts) == {"mf", "content"}


@pytest.mark.parametrize("picks", [SERIES[:1], [imdb(70)], [imdb(70), SERIES[0]]])
def test_unrated_picks_fall_back_to_content_on_top_of_the_bias(scorer, picks):
    result = scorer.recommend(picks, k=10)
    assert result.scenario is Scenario.UNRATED_ONLY
    assert set(result.ranked[0].parts) == {"bias", "content"}
    assert len(result.ranked) == len(RATED)


def test_mixed_picks_only_rated_ones_reach_the_taste_vector(scorer):
    rated_only = scorer.recommend([imdb(10)], k=10)
    mixed = scorer.recommend([imdb(10), SERIES[0]], k=10)
    assert mixed.scenario is Scenario.MIXED

    def part(result, name):
        return {r.title_id: r.parts[name] for r in result.ranked}

    assert part(mixed, "mf") == part(rated_only, "mf")
    assert part(mixed, "content") != part(rated_only, "content")


def test_unrated_titles_never_enter_the_main_list(scorer):
    unrated = {imdb(m) for m in NEW_FILMS} | set(SERIES)
    result = scorer.recommend([imdb(10)], k=10)
    assert not {r.title_id for r in result.ranked} & unrated
    assert {r.title_id for r in result.unrated} <= unrated
    similarities = [r.similarity for r in result.unrated]
    assert similarities == sorted(similarities, reverse=True) and min(similarities) > 0


def test_every_rated_title_picked_leaves_an_empty_main_list(scorer):
    assert scorer.recommend([imdb(m) for m in RATED], k=10).ranked == []


# ------------------------------------------------------------------------------- requests
def test_parts_add_up_and_scores_are_sorted_probabilities(scorer):
    ranked = scorer.recommend([imdb(20)], k=10).ranked
    scores = [r.score for r in ranked]
    assert scores == sorted(scores, reverse=True) and 0 < min(scores) <= max(scores) < 1
    assert all(sum(r.parts.values()) == pytest.approx(r.score) for r in ranked)


def test_order_and_repeats_of_the_picks_do_not_matter(scorer):
    a = scorer.recommend([imdb(10), imdb(30), SERIES[0]])
    assert a == scorer.recommend([SERIES[0], imdb(30), imdb(10), imdb(30)])


def test_hidden_titles_disappear_without_changing_the_others(scorer):
    before = scorer.recommend([imdb(10)], k=10).ranked
    after = scorer.recommend([imdb(10)], k=10, hidden=[before[0].title_id]).ranked
    assert after == before[1:]


def test_bad_requests_are_refused(scorer):
    with pytest.raises(UnknownTitleError, match="tt999"):
        scorer.recommend(["tt999", imdb(10)])
    with pytest.raises(ValueError, match="k must"):
        scorer.recommend([], k=0)


# ------------------------------------------------------------------------------- artifact
def test_manifest_records_what_the_model_is(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["schema_version"] == 1
    assert manifest["training"]["cutoff"] == "2021-07-01"
    assert manifest["model_version"].startswith("2021-07-01-")
    assert manifest["calibration"] == load_config("hybrid")["calibration"]
    assert len(manifest["feature_schema"]["content_features"]) == 5
    assert len(manifest["dataset"]["training_ratings_sha256"]) == 64
    assert "user_id" not in json.dumps(manifest)


def test_same_model_same_version(world, tmp_path):
    first = save_artifact(world[2], tmp_path / "a")
    second = save_artifact(world[2], tmp_path / "b")
    assert first["model_version"] == second["model_version"]


def test_damaged_or_foreign_artifacts_are_refused(folder):
    path = folder / "manifest.json"
    original = path.read_text()

    def edited(change):
        manifest = json.loads(original)
        change(manifest)
        path.write_text(json.dumps(manifest))

    edited(lambda m: m.update(schema_version=99))
    with pytest.raises(ArtifactError, match="schema 99"):
        load_artifact(folder)
    edited(lambda m: m["model"].update(cf_weight=0.1))
    with pytest.raises(ArtifactError, match="edited"):
        load_artifact(folder)
    path.write_text(original)
    arrays = folder / "arrays.npz"
    arrays.write_bytes(arrays.read_bytes()[:-1])
    with pytest.raises(ArtifactError, match="does not match"):
        load_artifact(folder)
    with pytest.raises(ArtifactError, match="Cannot read"):
        load_artifact(folder / "nowhere")


def test_serving_loads_nothing_but_numpy():
    code = (
        "import sys, recsys.serving.scorer as s;"
        "names = {m.split('.')[0] for m in sys.modules};"
        "print(sorted(names & {'torch','fastapi','pandas','scipy','yaml','pyarrow'}),"
        "sorted(m for m in sys.modules if m.startswith('recsys')))"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True).strip()
    assert out == (
        "[] ['recsys', 'recsys.serving', 'recsys.serving.artifact', 'recsys.serving.scorer']"
    )


# --------------------------------------------------------------------------- training data
def test_a_cutoff_inside_the_test_set_is_refused():
    with pytest.raises(ValueError, match="test set"):
        load_training_history("2022-07-02")


@pytest.mark.skipif(
    not (REPO_ROOT / "data/processed/marvel_ratings.parquet").exists(), reason="needs the data"
)
def test_training_history_is_the_one_the_evaluation_uses():
    ratings, catalog = load_ratings_and_catalog()
    expected = validation_data(ratings, release_dates_by_movie_id(catalog), "window_start").history
    history, _ = load_training_history("2021-07-01")
    pd.testing.assert_frame_equal(history, expected)
