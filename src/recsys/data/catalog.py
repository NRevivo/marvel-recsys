"""Load the hand-made Marvel catalogs and map the films to MovieLens movie ids.

MovieLens has no studio field, so the lists of Marvel films and series are kept by hand in
`resources/marvel/` and joined to other sources through IMDb ids.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

CATALOG_COLUMNS = ["title", "year", "imdb_id", "is_mcu", "is_animated"]
IMDB_ID_PATTERN = re.compile(r"^tt\d{7,8}$")
MOVIELENS_YEAR_PATTERN = re.compile(r"\((\d{4})\)\s*$")


@dataclass(frozen=True)
class CatalogMapping:
    """Result of joining the catalog to MovieLens.

    matched: catalog rows found in MovieLens, with `movie_id`, `tmdb_id` and `movielens_title`.
    unmatched: catalog rows with no MovieLens film (usually released after the dataset).
    year_mismatches: matched rows whose year differs from the MovieLens title year.
        A large gap points to a wrong IMDb id; a gap of one year is usually a release date
        difference between countries.
    """

    matched: pd.DataFrame
    unmatched: pd.DataFrame
    year_mismatches: pd.DataFrame


def load_marvel_catalog(path: Path) -> pd.DataFrame:
    """Read the hand-made catalog and check it is well formed.

    Raises ValueError on a missing column, a badly formatted IMDb id or a duplicate id,
    because each of these would make the join silently drop or double films.
    """
    catalog = pd.read_csv(path, dtype={"imdb_id": str})
    _validate_catalog(catalog)
    catalog["imdb_number"] = imdb_id_to_number(catalog["imdb_id"])
    return catalog


def _validate_catalog(catalog: pd.DataFrame) -> None:
    missing_columns = set(CATALOG_COLUMNS) - set(catalog.columns)
    if missing_columns:
        raise ValueError(f"Catalog is missing columns: {sorted(missing_columns)}")

    bad_ids = catalog.loc[~catalog["imdb_id"].str.match(IMDB_ID_PATTERN), "imdb_id"]
    if not bad_ids.empty:
        raise ValueError(f"Badly formatted IMDb ids: {bad_ids.tolist()}")

    duplicate_ids = catalog.loc[catalog["imdb_id"].duplicated(), "imdb_id"]
    if not duplicate_ids.empty:
        raise ValueError(f"Duplicate IMDb ids: {duplicate_ids.tolist()}")


def imdb_id_to_number(imdb_ids: pd.Series) -> pd.Series:
    """Turn 'tt0371746' or '0371746' into the integer 371746.

    Integers are the one format both sources agree on: IMDb writes 7 or 8 digits with
    leading zeros, and `links.csv` loses the zeros if it is read as a number.
    """
    return imdb_ids.astype(str).str.removeprefix("tt").astype("int64")


def load_movielens_links(links_path: Path, movies_path: Path) -> pd.DataFrame:
    """Read MovieLens links and titles into one table keyed by IMDb number.

    Returns columns: movie_id, imdb_number, tmdb_id, movielens_title.
    """
    links = pd.read_csv(links_path, dtype={"imdbId": str, "tmdbId": "Int64"})
    movies = pd.read_csv(movies_path, usecols=["movieId", "title"])
    links = links.merge(movies, on="movieId", how="left")
    return pd.DataFrame(
        {
            "movie_id": links["movieId"],
            "imdb_number": imdb_id_to_number(links["imdbId"]),
            "tmdb_id": links["tmdbId"],
            "movielens_title": links["title"],
        }
    )


def map_catalog_to_movielens(catalog: pd.DataFrame, links: pd.DataFrame) -> CatalogMapping:
    """Join the catalog to MovieLens by IMDb number and report what did not match."""
    joined = catalog.merge(links, on="imdb_number", how="left", validate="one_to_one")
    is_matched = joined["movie_id"].notna()

    matched = joined[is_matched].copy()
    matched["movie_id"] = matched["movie_id"].astype("int64")
    matched["movielens_year"] = _year_from_movielens_title(matched["movielens_title"])
    year_mismatches = matched[matched["year"] != matched["movielens_year"]]

    unmatched = joined.loc[~is_matched, CATALOG_COLUMNS]
    return CatalogMapping(matched=matched, unmatched=unmatched, year_mismatches=year_mismatches)


def _year_from_movielens_title(titles: pd.Series) -> pd.Series:
    """MovieLens titles end with the year, e.g. 'Iron Man (2008)'."""
    return titles.str.extract(MOVIELENS_YEAR_PATTERN, expand=False).astype("Int64")
