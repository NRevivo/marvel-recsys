"""Build the Marvel catalog (films and series) and save it as Parquet.

Checks every hand-written IMDb id against IMDb's title list, maps films to MovieLens ids,
and attaches IMDb's aggregate rating and vote count.

Usage: uv run python scripts/build_catalog.py
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

from recsys.data.catalog import (
    CatalogMapping,
    load_marvel_catalog,
    load_movielens_links,
    map_catalog_to_movielens,
)
from recsys.data.imdb import (
    FILM_TITLE_TYPES,
    SERIES_TITLE_TYPES,
    add_imdb_ratings,
    find_imdb_mismatches,
    load_imdb_ratings,
    load_imdb_titles,
)
from recsys.data.release_dates import load_release_dates

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"
OUTPUT_COLUMNS = [
    "kind",
    "movie_id",
    "title",
    "year",
    "imdb_id",
    "tmdb_id",
    "is_mcu",
    "is_animated",
    "imdb_rating",
    "imdb_votes",
    "imdb_genres",
    "release_date",
]


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    movielens_dir = REPO_ROOT / config["movielens_dir"]

    films = load_marvel_catalog(REPO_ROOT / config["films_path"])
    series = load_marvel_catalog(REPO_ROOT / config["series_path"])
    imdb_titles = check_imdb_ids(films, series, REPO_ROOT / config["imdb_titles_path"])

    links = load_movielens_links(movielens_dir / "links.csv", movielens_dir / "movies.csv")
    mapping = map_catalog_to_movielens(films, links)
    print_movielens_report(films, mapping)

    catalog = combine_films_and_series(films, mapping, series)
    catalog = add_imdb_ratings(catalog, load_imdb_ratings(REPO_ROOT / config["imdb_ratings_path"]))
    catalog = catalog.merge(
        imdb_titles[["imdb_number", "imdb_genres"]],
        on="imdb_number",
        how="left",
        validate="one_to_one",
    )

    # Verified release dates (scripts/build_release_dates.py): the evaluation protocol uses
    # them to decide which titles exist at a given time.
    release_dates = load_release_dates(
        REPO_ROOT / "resources" / "marvel" / "release_dates.csv",
        pd.Index(catalog["imdb_id"]),
    )
    catalog["release_date"] = release_dates.to_numpy()

    output_path = REPO_ROOT / config["processed_dir"] / "catalog.parquet"
    catalog[OUTPUT_COLUMNS].to_parquet(output_path, index=False)
    saved_to = output_path.relative_to(REPO_ROOT)
    print(f"\nSaved {len(films)} films and {len(series)} series to {saved_to}")


def check_imdb_ids(
    films: pd.DataFrame, series: pd.DataFrame, imdb_titles_path: Path
) -> pd.DataFrame:
    """Stop the build if any IMDb id points to the wrong title; return IMDb's rows for them."""
    all_numbers = pd.concat([films["imdb_number"], series["imdb_number"]])
    imdb_titles = load_imdb_titles(imdb_titles_path, all_numbers)
    mismatches = pd.concat(
        [
            find_imdb_mismatches(films, imdb_titles, FILM_TITLE_TYPES),
            find_imdb_mismatches(series, imdb_titles, SERIES_TITLE_TYPES),
        ]
    )
    if not mismatches.empty:
        print("IMDb ids that do not match IMDb's title list:")
        print(mismatches.to_string(index=False))
        sys.exit(1)
    print(f"IMDb check: all {len(all_numbers)} ids point to the expected title type and year.\n")
    return imdb_titles


def combine_films_and_series(
    films: pd.DataFrame, mapping: CatalogMapping, series: pd.DataFrame
) -> pd.DataFrame:
    """One table for all titles. `movie_id` is empty for series and for films MovieLens lacks."""
    movielens_ids = mapping.matched[["imdb_number", "movie_id", "tmdb_id"]]
    films = films.merge(movielens_ids, on="imdb_number", how="left", validate="one_to_one")
    films["kind"] = "film"
    series = series.assign(kind="series", movie_id=pd.NA, tmdb_id=pd.NA)
    catalog = pd.concat([films, series], ignore_index=True)
    catalog["movie_id"] = catalog["movie_id"].astype("Int64")
    catalog["tmdb_id"] = catalog["tmdb_id"].astype("Int64")
    return catalog


def print_movielens_report(films: pd.DataFrame, mapping: CatalogMapping) -> None:
    print(f"Catalog films:        {len(films)}")
    print(f"Found in MovieLens:   {len(mapping.matched)}")
    print(f"Not in MovieLens:     {len(mapping.unmatched)}")

    if not mapping.unmatched.empty:
        print("\nNot in MovieLens:")
        for row in mapping.unmatched.itertuples():
            print(f"  {row.title} ({row.year})  {row.imdb_id}")

    if not mapping.year_mismatches.empty:
        print("\nYear differs from MovieLens (check the IMDb id if the gap is large):")
        for row in mapping.year_mismatches.itertuples():
            print(f"  {row.title} ({row.year})  ->  {row.movielens_title}")


if __name__ == "__main__":
    main()
