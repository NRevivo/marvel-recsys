"""Write the catalog (118 titles) that the API serves to the React app.

    uv run python scripts/export_app_catalog.py                  # -> app_catalog.json
    uv run python scripts/export_app_catalog.py --without-tmdb   # -> app_catalog_no_tmdb.json

Both go to data/processed/ (gitignored) and need catalog.parquet (scripts/build_catalog.py).
The first also needs artwork.parquet and data/images (scripts/fetch_artwork.py). The second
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
    details_from_tmdb,
    details_without_tmdb,
)
from recsys.data.imdb import load_imdb_runtimes

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the catalog for the React app")
    parser.add_argument("--without-tmdb", action="store_true", help="use nothing from TMDB")
    without_tmdb = parser.parse_args().without_tmdb

    config = yaml.safe_load(CONFIG_PATH.read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]
    catalog = pd.read_parquet(processed_dir / "catalog.parquet")
    style = pd.read_csv(REPO_ROOT / "resources" / "marvel" / "style_scores.csv")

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
