from pathlib import Path

import pandas as pd
import pytest

from recsys.data.catalog import (
    imdb_id_to_number,
    load_marvel_catalog,
    load_movielens_links,
    map_catalog_to_movielens,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = REPO_ROOT / "resources" / "marvel" / "marvel_movies.csv"
MOVIELENS_DIR = REPO_ROOT / "data" / "raw" / "ml-32m"


def write_csv(path: Path, text: str) -> Path:
    path.write_text(text.strip() + "\n")
    return path


@pytest.fixture
def movielens_files(tmp_path: Path) -> tuple[Path, Path]:
    # One 7-digit id with a leading zero and one 8-digit id: the two formats in links.csv.
    links = write_csv(
        tmp_path / "links.csv",
        """
movieId,imdbId,tmdbId
59315,0371746,1726
260514,10872600,634649
""",
    )
    movies = write_csv(
        tmp_path / "movies.csv",
        """
movieId,title,genres
59315,Iron Man (2008),Action
260514,Spider-Man: No Way Home (2021),Action
""",
    )
    return links, movies


def test_imdb_id_to_number_ignores_prefix_and_leading_zeros():
    ids = pd.Series(["tt0371746", "0371746", "tt10872600"])
    assert imdb_id_to_number(ids).tolist() == [371746, 371746, 10872600]


def test_join_matches_7_and_8_digit_ids_and_reports_missing(tmp_path, movielens_files):
    catalog_path = write_csv(
        tmp_path / "catalog.csv",
        """
title,year,imdb_id,is_mcu,is_animated
Iron Man,2008,tt0371746,1,0
Spider-Man: No Way Home,2021,tt10872600,1,0
Future Film,2030,tt99999999,1,0
""",
    )
    catalog = load_marvel_catalog(catalog_path)
    links = load_movielens_links(*movielens_files)

    mapping = map_catalog_to_movielens(catalog, links)

    assert mapping.matched["movie_id"].tolist() == [59315, 260514]
    assert mapping.unmatched["title"].tolist() == ["Future Film"]
    assert mapping.year_mismatches.empty


def test_duplicate_imdb_id_is_rejected(tmp_path):
    catalog_path = write_csv(
        tmp_path / "catalog.csv",
        """
title,year,imdb_id,is_mcu,is_animated
Iron Man,2008,tt0371746,1,0
Iron Man again,2008,tt0371746,1,0
""",
    )
    with pytest.raises(ValueError, match="Duplicate"):
        load_marvel_catalog(catalog_path)


def test_badly_formatted_imdb_id_is_rejected(tmp_path):
    catalog_path = write_csv(
        tmp_path / "catalog.csv",
        """
title,year,imdb_id,is_mcu,is_animated
Iron Man,2008,371746,1,0
""",
    )
    with pytest.raises(ValueError, match="Badly formatted"):
        load_marvel_catalog(catalog_path)


@pytest.mark.skipif(not MOVIELENS_DIR.exists(), reason="MovieLens 32M not downloaded")
def test_real_catalog_matches_movielens_with_no_wrong_ids():
    catalog = load_marvel_catalog(CATALOG_PATH)
    links = load_movielens_links(MOVIELENS_DIR / "links.csv", MOVIELENS_DIR / "movies.csv")

    mapping = map_catalog_to_movielens(catalog, links)

    # Films missing from MovieLens must all be newer than the dataset (ratings end in 2023).
    assert (mapping.unmatched["year"] >= 2023).all()
    # A wrong IMDb id shows up as a big year gap; one year is a release date difference.
    year_gap = (mapping.matched["year"] - mapping.matched["movielens_year"]).abs()
    assert (year_gap <= 1).all()
