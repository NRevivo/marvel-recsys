"""Fetch the cast of every catalog title from TMDB, with a photo of each main character's actor.

Needs a TMDB key in .env and data/processed/artwork.parquet (scripts/fetch_artwork.py). Writes:
  data/processed/credits.json
  data/images/portraits/<person_id>.jpg
Nothing here is committed. Run scripts/export_app_catalog.py afterwards.

Usage: uv run python scripts/fetch_cast.py
"""

import json
from pathlib import Path

import pandas as pd
import yaml

from recsys.data.artwork import read_tmdb_credential
from recsys.data.cast import (
    download_portraits,
    fetch_credits,
    load_known_characters,
    main_characters,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    config = yaml.safe_load((REPO_ROOT / "configs" / "data.yaml").read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]
    artwork = pd.read_parquet(processed_dir / "artwork.parquet")
    animated = pd.read_parquet(processed_dir / "catalog.parquet").set_index("imdb_id").is_animated

    credits = fetch_credits(artwork, read_tmdb_credential(REPO_ROOT / ".env"))
    (processed_dir / "credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False))

    known = load_known_characters(REPO_ROOT / "resources" / "marvel" / "characters.json")
    shown = [
        character
        for title_id, entries in credits.items()
        for character in main_characters(entries, known.get(title_id, []), animated[title_id])
    ]
    people = {c["person_id"] for c in shown if c["person_id"]}
    downloaded = download_portraits(credits, people, REPO_ROOT / config["images_dir"])
    print(f"Titles with a cast: {len(credits)} of {len(artwork)}")
    recognized = sum(c["character_id"] is not None for c in shown)
    print(f"Main characters: {len(shown)}, {recognized} of them in characters.json")
    print(f"Photos: {len(people)} people, {downloaded} new")


if __name__ == "__main__":
    main()
