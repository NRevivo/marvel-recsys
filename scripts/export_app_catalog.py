"""Write the catalog (118 titles) that the API serves to the React app.

    uv run python scripts/export_app_catalog.py                  # -> app_catalog.json
    uv run python scripts/export_app_catalog.py --without-tmdb   # -> app_catalog_no_tmdb.json

Both go to data/processed/ (gitignored) and need catalog.parquet (scripts/build_catalog.py).
The first also needs scripts/fetch_artwork.py and scripts/fetch_cast.py to have run. The second
has nothing from TMDB and needs no key; docs/SETUP.md explains when to use it.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml

from recsys.data.app_catalog import (
    build_app_catalog,
    cast_records,
    details_from_tmdb,
    details_without_tmdb,
)
from recsys.data.cast import load_known_characters, main_characters
from recsys.data.imdb import load_imdb_runtimes
from recsys.features.content import build_content_vectors_from_files
from recsys.features.related import RELATED_WEIGHTS, related_titles

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"
RESOURCES_DIR = REPO_ROOT / "resources" / "marvel"


def load_cast(processed_dir: Path, catalog: pd.DataFrame) -> dict[str, list[dict]]:
    credits = json.loads((processed_dir / "credits.json").read_text())
    known = load_known_characters(RESOURCES_DIR / "characters.json")
    return {
        row.imdb_id: cast_records(
            main_characters(credits[row.imdb_id], known.get(row.imdb_id, []), row.is_animated)
        )
        for row in catalog.itertuples()
        if row.imdb_id in credits
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the catalog for the React app")
    parser.add_argument("--without-tmdb", action="store_true", help="use nothing from TMDB")
    without_tmdb = parser.parse_args().without_tmdb

    config = yaml.safe_load(CONFIG_PATH.read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]
    catalog = pd.read_parquet(processed_dir / "catalog.parquet")
    style = pd.read_csv(RESOURCES_DIR / "style_scores.csv")

    if without_tmdb:
        runtimes = load_imdb_runtimes(
            REPO_ROOT / config["imdb_titles_path"], catalog["imdb_id"].tolist()
        )
        details = details_without_tmdb(catalog, runtimes)
        out_path = processed_dir / "app_catalog_no_tmdb.json"
    else:
        artwork = pd.read_parquet(processed_dir / "artwork.parquet")
        details = details_from_tmdb(artwork, REPO_ROOT / config["images_dir"])
        out_path = processed_dir / "app_catalog.json"

    records = build_app_catalog(catalog, style, details)
    # What the page of one title adds: its main characters and the titles related to it.
    content = yaml.safe_load((REPO_ROOT / "configs" / "content.yaml").read_text())
    content["block_weights"] = RELATED_WEIGHTS
    related = related_titles(build_content_vectors_from_files(catalog, RESOURCES_DIR, content))
    cast = {} if without_tmdb else load_cast(processed_dir, catalog)
    for record in records:
        record["related"] = related[record["id"]]
        record["cast"] = cast.get(record["id"], [])
    out_path.write_text(json.dumps(records, indent=1, ensure_ascii=False))

    kinds = Counter(r["kind"] for r in records)
    print(f"Wrote {len(records)} titles ({kinds['film']} films, {kinds['series']} series)")
    print(f"  -> {out_path.relative_to(REPO_ROOT)}")
    for field in ("runtime", "genres") if without_tmdb else ("runtime", "genres", "blurb"):
        missing = [r["title"] for r in records if not r[field]]
        if missing:
            print(f"  missing {field}: {missing}")


if __name__ == "__main__":
    main()
