"""Fetch real posters and backdrops for every catalog title from TMDB.

Needs a TMDB key in .env (TMDB_API_KEY=...) and data/processed/catalog.parquet
(scripts/build_catalog.py). Writes:
  data/processed/artwork.parquet     one row per title: tmdb id, poster and backdrop paths
  data/images/posters/<imdb_id>.jpg
  data/images/backdrops/<imdb_id>.jpg
Nothing here is committed (data/ is gitignored; the artwork is copyrighted).

Usage: uv run python scripts/fetch_artwork.py
"""

from pathlib import Path

import pandas as pd
import yaml

from recsys.data.artwork import download_images, fetch_artwork_table, read_tmdb_credential

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]
    images_dir = REPO_ROOT / config["images_dir"]

    credential = read_tmdb_credential(REPO_ROOT / ".env")
    catalog = pd.read_parquet(
        processed_dir / "catalog.parquet", columns=["kind", "title", "imdb_id"]
    )

    artwork = fetch_artwork_table(catalog, credential)
    artwork.to_parquet(processed_dir / "artwork.parquet", index=False)

    counts = artwork.kind.value_counts()
    films, series = counts.get("film", 0), counts.get("series", 0)
    print(f"Titles: {len(artwork)}  (films {films}, series {series})")
    print(f"Found on TMDB: {artwork.tmdb_id.notna().sum()}")
    print(f"With poster:   {artwork.poster_path.notna().sum()}")
    print(f"With backdrop: {artwork.backdrop_path.notna().sum()}")
    wrong_kind = artwork[
        artwork.tmdb_type.notna()
        & (artwork.tmdb_type != artwork.kind.map({"film": "movie", "series": "tv"}))
    ]
    for row in wrong_kind.itertuples():
        print(f"  KIND MISMATCH: {row.title} ({row.imdb_id}) is '{row.tmdb_type}' on TMDB")
    for row in artwork[artwork.poster_path.isna()].itertuples():
        print(f"  NO POSTER: {row.title} ({row.imdb_id})")

    downloaded = download_images(artwork, images_dir)
    print(f"Downloaded {downloaded} new image files into {images_dir.relative_to(REPO_ROOT)}/")


if __name__ == "__main__":
    main()
