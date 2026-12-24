"""The catalog as the React app needs it: one record per title, in the shape of `Film` in
src/recsys/api/schemas.py.

Two versions, because TMDB's terms may not allow its content in this app (docs/SETUP.md):
- with TMDB: descriptions, runtimes, season counts, posters, and card colors taken from the
  posters (average color, darkened, so the card matches the artwork that loads over it);
- without TMDB: runtimes from IMDb and card colors from our own palette.
Title, year and dark tone are ours; genres and the order by votes are from IMDb.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

DARK_TONE_MAX = 3  # style_scores.csv uses 0..3
CARD_DARKNESS = 0.45  # keep fallback cards dark, like the hand-picked placeholder colors
# Dark enough for white text; used when there are no posters to take a color from.
CARD_PALETTE = (
    "#5c1a1f", "#1d2f55", "#24452f", "#4a2a5e", "#5e3a16",
    "#16464d", "#5a2340", "#33383f", "#4b4417", "#2b2a5c", "#613022",
)  # fmt: skip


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


def details_from_tmdb(artwork: pd.DataFrame, images_dir: Path) -> dict[str, dict]:
    """The fields of each title that come from TMDB: texts, runtimes, images and their colors."""
    return {
        row.imdb_id: {
            "runtime": format_runtime(row.kind, row.runtime_minutes, row.seasons),
            "color": poster_color(images_dir / "posters" / f"{row.imdb_id}.jpg"),
            "blurb": row.overview if isinstance(row.overview, str) else "",
            "posterUrl": f"/artwork/posters/{row.imdb_id}.jpg",
            "backdropUrl": f"/artwork/backdrops/{row.imdb_id}.jpg",
        }
        for row in artwork.itertuples(index=False)
    }


def details_without_tmdb(catalog: pd.DataFrame, runtimes: pd.Series) -> dict[str, dict]:
    """The same fields with nothing from TMDB: runtimes from IMDb, colors from our palette.

    `runtimes` is minutes per imdb_id. A series gets no season count, and no title has a
    description or image; the app then shows its color cards.
    """
    return {
        row.imdb_id: {
            "runtime": format_runtime(row.kind, runtimes.get(row.imdb_id), None),
            "color": CARD_PALETTE[int(row.imdb_id.removeprefix("tt")) % len(CARD_PALETTE)],
            "blurb": "",
        }
        for row in catalog.itertuples(index=False)
    }


def cast_records(characters: list[dict]) -> list[dict]:
    """The main characters of one title (data/cast.py), in the shape of `CastMember`."""
    return [
        {
            "name": c["name"],
            "actor": c["actor"],
            "characterId": c["character_id"],
            "portraitUrl": f"/artwork/portraits/{c['person_id']}.jpg" if c["person_id"] else None,
        }
        for c in characters
    ]


def build_app_catalog(
    catalog: pd.DataFrame, style: pd.DataFrame, details: dict[str, dict]
) -> list[dict]:
    """One dict per title, most-voted first (so familiar titles lead the onboarding grid).

    `details` comes from one of the two functions above.
    """
    merged = catalog.merge(
        style[["imdb_id", "dark_tone"]], on="imdb_id", how="left", validate="one_to_one"
    )
    merged = merged.sort_values("imdb_votes", ascending=False, kind="stable")
    return [
        {
            "id": row.imdb_id,
            "imdbId": row.imdb_id,
            "kind": row.kind,
            "title": row.title,
            "year": int(row.year),
            "genres": [g for g in (row.imdb_genres or "").split(",") if g],
            "tone": 0.5 if pd.isna(row.dark_tone) else round(row.dark_tone / DARK_TONE_MAX, 2),
            **details[row.imdb_id],
        }
        for row in merged.itertuples(index=False)
    ]
