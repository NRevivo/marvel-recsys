"""The catalog as the React app needs it: one record per title, in the shape of `Film` in
frontend/src/types.ts.

Joins three tables on imdb_id: the built catalog (title, year, kind, IMDb genres and votes),
the TMDB artwork table (overview, runtime, seasons) and the hand-made style scores (dark tone).
The card color is the poster's average color, darkened, so the fallback card and the
loading state match the artwork.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

DARK_TONE_MAX = 3  # style_scores.csv uses 0..3
CARD_DARKNESS = 0.45  # keep fallback cards dark, like the hand-picked placeholder colors


def format_runtime(kind: str, runtime_minutes: float | None, seasons: float | None) -> str:
    """'2h 6m' for a film, '3 seasons' for a series, '' when unknown."""
    if kind == "film":
        if pd.isna(runtime_minutes):
            return ""
        hours, minutes = divmod(int(runtime_minutes), 60)
        return f"{hours}h {minutes}m" if hours else f"{minutes}m"
    if pd.isna(seasons):
        return "Series"
    return f"{int(seasons)} season" + ("" if int(seasons) == 1 else "s")


def poster_color(poster_path: Path) -> str:
    """Average color of the poster, darkened, as #rrggbb. Gray when there is no poster."""
    if not poster_path.exists():
        return "#2a2a2e"
    with Image.open(poster_path) as image:
        pixels = np.asarray(image.convert("RGB").resize((20, 30)), dtype=float)
    r, g, b = (pixels.reshape(-1, 3).mean(axis=0) * CARD_DARKNESS).round().astype(int)
    return f"#{r:02x}{g:02x}{b:02x}"


def build_app_catalog(
    catalog: pd.DataFrame, artwork: pd.DataFrame, style: pd.DataFrame, images_dir: Path
) -> list[dict]:
    """One dict per title, most-voted first (so familiar titles lead the onboarding grid)."""
    merged = catalog.merge(
        artwork[["imdb_id", "overview", "runtime_minutes", "seasons"]],
        on="imdb_id",
        how="left",
        validate="one_to_one",
    ).merge(style[["imdb_id", "dark_tone"]], on="imdb_id", how="left", validate="one_to_one")
    merged = merged.sort_values("imdb_votes", ascending=False, kind="stable")

    records = []
    for row in merged.itertuples(index=False):
        records.append(
            {
                "id": row.imdb_id,
                "imdbId": row.imdb_id,
                "kind": row.kind,
                "title": row.title,
                "year": int(row.year),
                "runtime": format_runtime(row.kind, row.runtime_minutes, row.seasons),
                "genres": [g for g in (row.imdb_genres or "").split(",") if g],
                "tone": 0.5 if pd.isna(row.dark_tone) else round(row.dark_tone / DARK_TONE_MAX, 2),
                "color": poster_color(images_dir / "posters" / f"{row.imdb_id}.jpg"),
                "blurb": row.overview if isinstance(row.overview, str) else "",
                "posterUrl": f"/artwork/posters/{row.imdb_id}.jpg",
                "backdropUrl": f"/artwork/backdrops/{row.imdb_id}.jpg",
            }
        )
    return records
