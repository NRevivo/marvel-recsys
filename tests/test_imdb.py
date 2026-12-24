from pathlib import Path

import pandas as pd
import pytest

from recsys.data.catalog import load_marvel_catalog
from recsys.data.imdb import (
    FILM_TITLE_TYPES,
    SERIES_TITLE_TYPES,
    add_imdb_ratings,
    find_imdb_mismatches,
    load_imdb_ratings,
    load_imdb_runtimes,
    load_imdb_titles,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_DIR = REPO_ROOT / "resources" / "marvel"
IMDB_TITLES_PATH = REPO_ROOT / "data" / "raw" / "imdb" / "title.basics.tsv.gz"


@pytest.fixture
def basics_path(tmp_path: Path) -> Path:
    basics_path = tmp_path / "title.basics.tsv"
    basics_path.write_text(
        "tconst\ttitleType\tprimaryTitle\toriginalTitle\tisAdult\tstartYear\tendYear\t"
        "runtimeMinutes\tgenres\n"
        "tt0371746\tmovie\tIron Man\tIron Man\t0\t2008\t\\N\t126\tAction\n"
        "tt9140554\ttvSeries\tLoki\tLoki\t0\t2021\t\\N\t\\N\tAction\n"
        "tt9428488\ttvEpisode\tOnce Upon a Deadpool\tOnce Upon a Deadpool\t0\t2018"
        "\t\\N\t\\N\tComedy\n"
        "tt0000001\tshort\tNot wanted\tNot wanted\t0\t1894\t\\N\t1\tShort\n"
    )
    return basics_path


@pytest.fixture
def imdb_titles(basics_path: Path) -> pd.DataFrame:
    return load_imdb_titles(basics_path, pd.Series([371746, 9140554, 9428488]))


def test_runtimes_leave_out_unknown_ones(basics_path: Path):
    runtimes = load_imdb_runtimes(basics_path, ["tt0371746", "tt9140554"])
    assert runtimes.to_dict() == {"tt0371746": 126}


def make_catalog(rows: list[tuple[str, int, int]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["title", "year", "imdb_number"]).assign(
        imdb_id=lambda df: "tt" + df["imdb_number"].astype(str).str.zfill(7)
    )


def test_load_imdb_titles_keeps_only_wanted_ids(imdb_titles):
    assert sorted(imdb_titles["imdb_number"]) == [371746, 9140554, 9428488]


def test_correct_ids_pass(imdb_titles):
    films = make_catalog([("Iron Man", 2008, 371746)])
    series = make_catalog([("Loki", 2021, 9140554)])

    assert find_imdb_mismatches(films, imdb_titles, FILM_TITLE_TYPES).empty
    assert find_imdb_mismatches(series, imdb_titles, SERIES_TITLE_TYPES).empty


def test_wrong_type_far_year_and_unknown_id_are_flagged(imdb_titles):
    films = make_catalog(
        [
            ("Once Upon a Deadpool", 2018, 9428488),  # id of a TV episode, not the film
            ("Iron Man", 2015, 371746),  # year 7 years off: a typo or wrong id
            ("Unknown", 2020, 1234567),  # not in IMDb at all
        ]
    )
    mismatches = find_imdb_mismatches(films, imdb_titles, FILM_TITLE_TYPES)

    assert mismatches["title"].tolist() == ["Once Upon a Deadpool", "Iron Man", "Unknown"]


def test_one_year_gap_is_allowed(imdb_titles):
    films = make_catalog([("Iron Man", 2009, 371746)])
    assert find_imdb_mismatches(films, imdb_titles, FILM_TITLE_TYPES).empty


def test_imdb_ratings_attach_by_id_and_leave_missing_titles_empty(tmp_path):
    ratings_path = tmp_path / "title.ratings.tsv"
    ratings_path.write_text("tconst\taverageRating\tnumVotes\ntt0371746\t7.9\t1000\n")
    catalog = pd.DataFrame({"title": ["Iron Man", "Unrated"], "imdb_number": [371746, 1]})

    rated = add_imdb_ratings(catalog, load_imdb_ratings(ratings_path))

    assert rated["imdb_rating"].tolist()[0] == 7.9
    assert rated["imdb_votes"].tolist()[0] == 1000
    assert rated["imdb_rating"].isna().tolist() == [False, True]


@pytest.mark.skipif(not IMDB_TITLES_PATH.exists(), reason="IMDb title.basics not downloaded")
def test_every_hand_written_imdb_id_matches_imdb():
    films = load_marvel_catalog(RESOURCES_DIR / "marvel_movies.csv")
    series = load_marvel_catalog(RESOURCES_DIR / "marvel_series.csv")
    titles = load_imdb_titles(
        IMDB_TITLES_PATH, pd.concat([films["imdb_number"], series["imdb_number"]])
    )

    assert find_imdb_mismatches(films, titles, FILM_TITLE_TYPES).empty
    assert find_imdb_mismatches(series, titles, SERIES_TITLE_TYPES).empty
