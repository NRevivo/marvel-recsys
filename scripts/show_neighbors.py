"""Print the most similar titles by content vector: a sanity check.

Usage:
    uv run python scripts/show_neighbors.py                      # default titles
    uv run python scripts/show_neighbors.py "Logan (2017)" "Loki (2021)"
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

from recsys.features.content import build_content_vectors_from_files, cosine_similarity_matrix

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TITLES = [
    "Iron Man (2008)",
    "Logan (2017)",
    "Guardians of the Galaxy (2014)",
    "Daredevil (2015)",
]
NUM_NEIGHBORS = 5


def main() -> None:
    catalog = pd.read_parquet(REPO_ROOT / "data" / "processed" / "catalog.parquet")
    content_config = yaml.safe_load((REPO_ROOT / "configs" / "content.yaml").read_text())
    vectors = build_content_vectors_from_files(
        catalog, REPO_ROOT / "resources" / "marvel", content_config
    )
    similarity = cosine_similarity_matrix(vectors)

    # Series are marked: they are checked by eye only (MovieLens has no series ratings).
    labels = catalog.set_index("imdb_id").apply(
        lambda row: f"{row.title} ({row.year})" + (" [series]" if row.kind == "series" else ""),
        axis=1,
    )
    similarity.index = similarity.columns = labels.loc[similarity.index]

    for title in sys.argv[1:] or DEFAULT_TITLES:
        neighbors = similarity[title].drop(title).nlargest(NUM_NEIGHBORS)
        print(f"\n{title}")
        for neighbor, score in neighbors.items():
            print(f"  {score:.2f}  {neighbor}")

    iron_man = similarity["Iron Man (2008)"].drop("Iron Man (2008)")
    rank_of_eternals = int(iron_man.rank(ascending=False)["Eternals (2021)"])
    print(
        f"\nIron Man vs Eternals: {iron_man['Eternals (2021)']:.2f} "
        f"(rank {rank_of_eternals} of {len(iron_man)}; should be far)"
    )


if __name__ == "__main__":
    main()
