"""Read IMDb's official non-commercial datasets and attach them to the catalog.

Files come from https://developer.imdb.com/non-commercial-datasets/ (personal,
non-commercial use). They hold one aggregate row per title, not per-user ratings, so they
can feed popularity and quality signals but not collaborative filtering.
"""

from pathlib import Path

import duckdb
import pandas as pd

from recsys.data.catalog import imdb_id_to_number

FILM_TITLE_TYPES = {"movie"}
SERIES_TITLE_TYPES = {"tvSeries", "tvMiniSeries"}
MAX_YEAR_GAP = 1


def load_imdb_ratings(path: Path) -> pd.DataFrame:
    """Read `title.ratings.tsv.gz`.

    Returns columns: imdb_number, imdb_rating (0 to 10 average), imdb_votes.
    """
    ratings = pd.read_csv(path, sep="\t", dtype={"tconst": str})
    return pd.DataFrame(
        {
            "imdb_number": imdb_id_to_number(ratings["tconst"]),
            "imdb_rating": ratings["averageRating"],
            "imdb_votes": ratings["numVotes"],
        }
    )


def add_imdb_ratings(catalog: pd.DataFrame, imdb_ratings: pd.DataFrame) -> pd.DataFrame:
    """Attach IMDb rating and vote count to each catalog row (left join, NaN if missing)."""
    return catalog.merge(imdb_ratings, on="imdb_number", how="left", validate="one_to_one")


def load_imdb_titles(path: Path, imdb_numbers: pd.Series) -> pd.DataFrame:
    """Read `title.basics.tsv.gz`, keeping only the given titles.

    The file has about 12 million rows, so it is read in chunks and filtered as it goes.
    Returns columns: imdb_number, imdb_title, imdb_type, imdb_year, imdb_genres
    (comma-separated, up to three, e.g. 'Action,Adventure,Sci-Fi').
    """
    wanted = set(imdb_numbers)
    kept_chunks = []
    chunks = pd.read_csv(
        path,
        sep="\t",
        usecols=["tconst", "titleType", "primaryTitle", "startYear", "genres"],
        dtype=str,
        quoting=3,  # csv.QUOTE_NONE: titles contain stray quote characters
        chunksize=1_000_000,
    )
    for chunk in chunks:
        chunk["imdb_number"] = imdb_id_to_number(chunk["tconst"])
        kept_chunks.append(chunk[chunk["imdb_number"].isin(wanted)])
    titles = pd.concat(kept_chunks, ignore_index=True)
    return pd.DataFrame(
        {
            "imdb_number": titles["imdb_number"],
            "imdb_title": titles["primaryTitle"],
            "imdb_type": titles["titleType"],
            "imdb_year": pd.to_numeric(titles["startYear"], errors="coerce").astype("Int64"),
            "imdb_genres": titles["genres"].replace("\\N", ""),
        }
    )


def load_imdb_runtimes(path: Path, imdb_ids: list[str]) -> pd.Series:
    """Minutes per imdb_id from `title.basics.tsv.gz`. Titles without a runtime are left out."""
    query = """
        SELECT tconst AS imdb_id, TRY_CAST(runtimeMinutes AS INTEGER) AS minutes
        FROM read_csv(?, delim = '\t', header = true, quote = '', all_varchar = true)
        WHERE tconst IN (SELECT UNNEST(?)) AND minutes IS NOT NULL
    """
    with duckdb.connect(config={"threads": 2}) as connection:
        table = connection.execute(query, [str(path), imdb_ids]).df()
    return table.set_index("imdb_id")["minutes"]


def find_imdb_mismatches(
    catalog: pd.DataFrame, imdb_titles: pd.DataFrame, expected_types: set[str]
) -> pd.DataFrame:
    """Return catalog rows whose IMDb id looks wrong.

    A row is suspect if its id is not in IMDb, points to the wrong kind of title (an episode
    instead of a series, say), or has a start year more than one year away. One year is
    allowed because release dates differ between countries.
    """
    joined = catalog.merge(imdb_titles, on="imdb_number", how="left", validate="one_to_one")
    is_missing = joined["imdb_type"].isna()
    is_wrong_type = ~joined["imdb_type"].isin(expected_types)
    is_far_year = (joined["year"] - joined["imdb_year"]).abs() > MAX_YEAR_GAP
    is_suspect = is_missing | is_wrong_type | is_far_year.fillna(True)
    return joined.loc[
        is_suspect, ["title", "year", "imdb_id", "imdb_title", "imdb_type", "imdb_year"]
    ]
