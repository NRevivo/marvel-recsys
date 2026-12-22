"""Regression tests: a title that is not released in the evaluation window must never reach a
recommendation list, a relevant set, an ideal ranking or the coverage denominator."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from recsys.data.release_dates import load_release_dates, pick_film_dates
from recsys.evaluation.evaluator import available_ranking, evaluate_scenarios
from recsys.evaluation.protocol import (
    available_movie_ids,
    drop_pre_release_ratings,
    make_evaluation_data,
)
from recsys.models.bias import BiasBaseline
from recsys.models.content import ContentRecommender
from recsys.models.item_knn import ItemKNN
from recsys.models.mf import MatrixFactorization
from recsys.models.popularity import PopularityRecommender
from recsys.models.torch_mf import TorchMF

REPO_ROOT = Path(__file__).resolve().parents[1]
JUN_2021 = int(pd.Timestamp("2021-06-01", tz="UTC").timestamp())  # train
AUG_2021 = int(pd.Timestamp("2021-08-01", tz="UTC").timestamp())  # validation
JAN_2022 = int(pd.Timestamp("2022-01-15", tz="UTC").timestamp())  # validation, after 12 is out

# Film 10, 11: old. 12: released inside the validation window. 13: released after it.
RELEASES = pd.Series(
    pd.to_datetime(["2010-01-01", "2012-01-01", "2021-12-15", "2022-07-06"]),
    index=[10, 11, 12, 13],
)


def ratings(rows: list[tuple[int, int, float, int]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])


# ------------------------------------------------------------------------------- protocol
def test_available_means_released_strictly_before_the_cutoff():
    assert available_movie_ids(RELEASES, "2022-07-01") == {10, 11, 12}
    assert available_movie_ids(RELEASES, "2021-12-15") == {10, 11}  # release day: not yet


def test_ratings_before_release_are_dropped_and_unknown_films_kept():
    rows = ratings([(1, 13, 5.0, JUN_2021), (1, 10, 4.0, JUN_2021), (1, 99, 3.0, JUN_2021)])
    kept, dropped = drop_pre_release_ratings(rows, RELEASES)
    assert dropped == 1
    assert sorted(kept["movie_id"]) == [10, 99]


def protocol_data(availability: str):
    rows = ratings(
        [(1, 10, 4.0, JUN_2021), (1, 11, 4.0, JUN_2021), (1, 12, 5.0, JAN_2022)]
        + [(2, 10, 4.0, JUN_2021), (2, 13, 5.0, AUG_2021)]  # 13 rated before its release
    )
    return make_evaluation_data(
        rows, "2021-07-01", "2022-07-01", 1, 1, release_dates=RELEASES, availability=availability
    )


def test_window_end_keeps_titles_released_inside_the_window():
    data = protocol_data("window_end")
    assert data.candidate_movie_ids == {10, 11, 12}
    assert data.unavailable_movie_ids == {13}
    assert data.availability_cutoff == "2022-07-01"
    assert 13 not in set(data.target["movie_id"])  # pre-release rating dropped
    assert data.num_pre_release_ratings_dropped == 1


def test_window_start_excludes_titles_released_inside_the_window():
    data = protocol_data("window_start")
    assert data.candidate_movie_ids == {10, 11}
    assert data.unavailable_movie_ids == {12, 13}


def test_final_run_needs_the_end_of_the_test_window():
    with pytest.raises(ValueError, match="test_end"):
        make_evaluation_data(
            ratings([(1, 10, 4.0, JUN_2021)]),
            "2021-07-01",
            "2022-07-01",
            1,
            1,
            final=True,
            release_dates=RELEASES,
        )


def test_unknown_availability_mode_is_rejected():
    with pytest.raises(ValueError):
        make_evaluation_data(
            ratings([(1, 10, 4.0, JUN_2021)]),
            "2021-07-01",
            "2022-07-01",
            1,
            1,
            availability="whenever",
        )


# ------------------------------------------------------------------------------ evaluator
class FutureFirst:
    """Puts the unreleased film 13 at the top of every list."""

    def fit(self, history: pd.DataFrame) -> None:
        self.seen = history.groupby("user_id")["movie_id"].agg(set).to_dict()

    def recommend(self, user_id: int, k: int):
        from recsys.models.base import ScoredItem

        order = [m for m in [13, 12, 11, 10] if m not in self.seen.get(user_id, set())]
        return [ScoredItem(movie_id=m, score=-i) for i, m in enumerate(order)][:k]


EVAL_HISTORY = ratings([(1, 10, 4.0, 0), (2, 10, 4.0, 0), (2, 11, 4.0, 0)])
# User 1 liked 12 (available) and 13 (not); user 2 liked only 13 (not available).
EVAL_TARGET = ratings([(1, 12, 5.0, 1), (1, 13, 5.0, 1), (2, 13, 5.0, 1)])


def test_future_title_never_reaches_a_list_and_is_never_relevant():
    model = FutureFirst()
    model.fit(EVAL_HISTORY)
    assert available_ranking(model, 1, {10, 11, 12}, frozenset({13})) == [12, 11]
    report = evaluate_scenarios(
        FutureFirst(), EVAL_HISTORY, EVAL_TARGET, {10, 11, 12}, [1, 5], 4.0, frozenset({13})
    )
    # User 2 liked only the unreleased film: not eligible. User 1's ideal ranking holds one
    # relevant film (12), not two, and 12 is first once 13 is removed: NDCG@1 = 1.
    assert report.full.num_users == 1
    assert report.full.num_relevant == 1
    assert report.full.metrics["ndcg@1"] == 1.0
    assert report.full.num_candidates == 3  # coverage denominator: available films only


def test_without_the_filter_a_future_title_fails_loudly():
    model = FutureFirst()
    model.fit(EVAL_HISTORY)
    with pytest.raises(AssertionError, match="outside the candidates"):
        available_ranking(model, 1, {10, 11, 12})


def real_models():
    vectors = pd.DataFrame(np.eye(4), index=[10, 11, 12, 13])
    return {
        "popularity": PopularityRecommender(min_rating=4.0),
        "bias": BiasBaseline(item_reg=0.0, user_reg=0.0),
        "content": ContentRecommender(vectors, PopularityRecommender(4.0), 4.0),
        "item_knn": ItemKNN(BiasBaseline(), k_neighbors=5),
        "mf_sgd": MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, seed=0),
        "mf_als": MatrixFactorization(n_factors=2, max_epochs=3, min_epochs=1, solver="als"),
        "torch_mse": TorchMF(loss="mse", n_factors=2, max_epochs=3, min_epochs=1),
        "torch_bpr": TorchMF(loss="bpr", n_factors=2, max_epochs=3, min_epochs=1),
    }


@pytest.mark.parametrize("name", list(real_models()))
def test_no_real_model_puts_an_unreleased_title_in_a_list(name):
    # The unreleased film 13 is the most liked film in history (as if MovieLens had
    # pre-release ratings left), so every model would rank it first without the filter.
    history = ratings(
        [(u, 13, 5.0, 0) for u in range(1, 8)]
        + [(u, 10, 3.0, 0) for u in range(1, 8)]
        + [(8, 11, 4.0, 0), (8, 10, 2.0, 0), (9, 12, 4.0, 0)]
    )
    model = real_models()[name]
    model.fit(history)
    for user_id in [1, 8, 9, 999]:
        assert 13 not in available_ranking(model, user_id, {10, 11, 12}, frozenset({13}))


# ----------------------------------------------------------------------- real release dates
def test_tmdb_picks_earliest_theatrical_date_and_ignores_premieres():
    response = {
        "results": [
            {
                "iso_3166_1": "US",
                "release_dates": [
                    {"release_date": "2021-12-13T00:00:00.000Z", "type": 1},  # premiere
                    {"release_date": "2021-12-17T00:00:00.000Z", "type": 3},
                ],
            },
            {
                "iso_3166_1": "GB",
                "release_dates": [
                    {"release_date": "2021-12-15T00:00:00.000Z", "type": 3},
                    {"release_date": "2022-03-01T00:00:00.000Z", "type": 4},  # digital
                ],
            },
        ]
    }
    assert pick_film_dates(response) == {
        "release_date": "2021-12-15",
        "us_release_date": "2021-12-17",
    }


def test_committed_release_dates_cover_the_catalog_and_keep_future_films_out():
    path = REPO_ROOT / "resources" / "marvel" / "release_dates.csv"
    table = pd.read_csv(path, dtype={"imdb_id": str})
    dates = load_release_dates(path, pd.Index(table["imdb_id"]))
    assert len(dates) == 118
    by_title = dict(zip(table["title"], dates, strict=True))
    validation_end = pd.Timestamp("2022-07-01")
    for title in [
        "Thor: Love and Thunder",
        "Guardians of the Galaxy Vol. 3",
        "Spider-Man: Across the Spider-Verse",
        "Black Panther: Wakanda Forever",
        "Ant-Man and the Wasp: Quantumania",
    ]:
        assert by_title[title] >= validation_end, title
    for title in [
        "Black Widow",
        "Spider-Man: No Way Home",
        "Morbius",
        "Doctor Strange in the Multiverse of Madness",
    ]:
        assert pd.Timestamp("2021-07-01") <= by_title[title] < validation_end, title
    assert table["check"].notna().all()
