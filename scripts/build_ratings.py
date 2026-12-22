"""Save every MovieLens rating of the Marvel films as Parquet, unfiltered.

The activity rules (users >= 5 ratings, films >= 50) are NOT applied here. They are applied
to the history of each evaluation run only (src/recsys/evaluation/protocol.py), so the
decision to keep a user never depends on ratings from after the cutoff.

Needs data/processed/catalog.parquet from scripts/build_catalog.py.
Usage: uv run python scripts/build_ratings.py
"""

from pathlib import Path

import pandas as pd
import yaml

from recsys.data.ratings import count_ratings, load_ratings_for_movies

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "configs" / "data.yaml"


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]

    catalog = pd.read_parquet(processed_dir / "catalog.parquet")
    movie_ids = catalog["movie_id"].dropna().astype(int).tolist()
    ratings_path = REPO_ROOT / config["movielens_dir"] / "ratings.csv"

    ratings = load_ratings_for_movies(ratings_path, movie_ids)
    print(count_ratings(ratings, "Marvel films only, unfiltered"))

    output_path = processed_dir / "marvel_ratings.parquet"
    ratings.to_parquet(output_path, index=False)
    print(f"Saved to {output_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
