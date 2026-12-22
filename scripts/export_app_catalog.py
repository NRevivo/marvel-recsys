"""Write the full catalog (118 titles) for the React app.

Needs data/processed/catalog.parquet (scripts/build_catalog.py) and
data/processed/artwork.parquet + data/images (scripts/fetch_artwork.py).
Writes data/processed/app_catalog.json, which frontend/src/data/catalog.ts imports.
Gitignored like the rest of data/: the overviews and images come from TMDB.

Usage: uv run python scripts/export_app_catalog.py
"""

import json
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml

from recsys.data.app_catalog import build_app_catalog

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]

    catalog = pd.read_parquet(processed_dir / "catalog.parquet")
    artwork = pd.read_parquet(processed_dir / "artwork.parquet")
    style = pd.read_csv(REPO_ROOT / "resources" / "marvel" / "style_scores.csv")

    records = build_app_catalog(catalog, artwork, style, REPO_ROOT / config["images_dir"])
    out_path = processed_dir / "app_catalog.json"
    out_path.write_text(json.dumps(records, indent=1, ensure_ascii=False))

    kinds = Counter(r["kind"] for r in records)
    print(f"Wrote {len(records)} titles ({kinds['film']} films, {kinds['series']} series)")
    print(f"  -> {out_path.relative_to(REPO_ROOT)}")
    for field in ("runtime", "genres", "blurb"):
        missing = [r["title"] for r in records if not r[field]]
        if missing:
            print(f"  missing {field}: {missing}")


if __name__ == "__main__":
    main()
