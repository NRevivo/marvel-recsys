"""Poster and backdrop artwork for the catalog, from the TMDB API.

TMDB's /find endpoint looks a title up by its IMDb id, so films and series use the same call
and no title matching is needed. The answer holds image *paths* (e.g. "/abc123.jpg"); the full
URL is the image base URL + a size + the path.

Images are downloaded into data/ and never committed: the repo is public and the artwork is
copyrighted. Only this code is versioned; anyone with a TMDB key can rebuild the images.
"""

import json
import os
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

import certifi
import pandas as pd

API_BASE = "https://api.themoviedb.org/3"
IMAGE_BASE = "https://image.tmdb.org/t/p"
POSTER_SIZE = "w500"  # 500 px wide: sharp on a phone shelf card, ~50 KB each
BACKDROP_SIZE = "w1280"  # for the hero banner and the detail sheet

# python.org builds on macOS ship without root certificates; certifi's bundle makes HTTPS work
# the same on every machine.
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

ARTWORK_COLUMNS = [
    "imdb_id",
    "kind",
    "title",
    "tmdb_id",
    "tmdb_type",
    "poster_path",
    "backdrop_path",
    "overview",
    "runtime_minutes",
    "seasons",
]


def read_tmdb_credential(env_file: Path) -> str:
    """Return the TMDB credential from the environment or from a local .env file.

    Accepts either a v4 "API Read Access Token" (long, starts with "eyJ") or a v3 "API Key"
    (32 hex characters). The variable name is TMDB_API_KEY in both cases.
    """
    value = os.environ.get("TMDB_API_KEY")
    if not value and env_file.exists():
        for line in env_file.read_text().splitlines():
            key, _, raw = line.partition("=")
            if key.strip() == "TMDB_API_KEY":
                value = raw.strip().strip("\"'")
    if not value:
        raise RuntimeError(
            f"TMDB_API_KEY not set. Add a line TMDB_API_KEY=... to {env_file} (it is gitignored)."
        )
    return value


def build_request(
    endpoint: str, credential: str, params: dict | None = None
) -> urllib.request.Request:
    """Build a TMDB request; a v4 token goes in a header, a v3 key in the query string."""
    params = dict(params or {})
    headers = {"accept": "application/json"}
    if credential.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {credential}"
    else:
        params["api_key"] = credential
    query = f"?{urllib.parse.urlencode(params)}" if params else ""
    return urllib.request.Request(f"{API_BASE}{endpoint}{query}", headers=headers)


def build_find_request(imdb_id: str, credential: str) -> urllib.request.Request:
    """/find looks a title up by its IMDb id (films and series alike)."""
    return build_request(f"/find/{imdb_id}", credential, {"external_source": "imdb_id"})


def build_details_request(tmdb_type: str, tmdb_id: int, credential: str) -> urllib.request.Request:
    """/movie/<id> or /tv/<id>: has the runtime or season count that /find does not."""
    return build_request(f"/{tmdb_type}/{tmdb_id}", credential, {"language": "en-US"})


def get_json(request: urllib.request.Request) -> dict:
    with urllib.request.urlopen(request, timeout=20, context=SSL_CONTEXT) as resp:
        return json.load(resp)


def pick_artwork(find_response: dict, kind: str) -> dict:
    """Choose the TMDB entry that matches the catalog kind and return its id and image paths.

    A film should be in movie_results and a series in tv_results. Looking in the expected list
    first matters: an IMDb id belongs to one title, but checking the right list makes a wrong
    id in our CSV show up as "missing" instead of silently taking another kind of title.
    """
    expected, other = (
        ("movie_results", "tv_results") if kind == "film" else ("tv_results", "movie_results")
    )
    for key in (expected, other):
        results = find_response.get(key) or []
        if results:
            hit = results[0]
            return {
                "tmdb_id": hit.get("id"),
                "tmdb_type": "movie" if key == "movie_results" else "tv",
                "poster_path": hit.get("poster_path"),
                "backdrop_path": hit.get("backdrop_path"),
            }
    return {"tmdb_id": None, "tmdb_type": None, "poster_path": None, "backdrop_path": None}


def pick_details(details: dict, tmdb_type: str) -> dict:
    """Keep the overview, plus the runtime for a film or the number of seasons for a series."""
    return {
        "overview": details.get("overview") or None,
        "runtime_minutes": (details.get("runtime") or None) if tmdb_type == "movie" else None,
        "seasons": (details.get("number_of_seasons") or None) if tmdb_type == "tv" else None,
    }


def image_url(path: str, size: str) -> str:
    return f"{IMAGE_BASE}/{size}{path}"


def fetch_artwork_table(
    catalog: pd.DataFrame, credential: str, pause: float = 0.05
) -> pd.DataFrame:
    """Per catalog row: /find for the TMDB id and image paths, then details for the overview,
    runtime (films) or season count (series). Returns one row per title."""
    rows = []
    for item in catalog.itertuples(index=False):
        artwork = pick_artwork(get_json(build_find_request(item.imdb_id, credential)), item.kind)
        details = {"overview": None, "runtime_minutes": None, "seasons": None}
        if artwork["tmdb_id"] is not None:
            request = build_details_request(artwork["tmdb_type"], artwork["tmdb_id"], credential)
            details = pick_details(get_json(request), artwork["tmdb_type"])
        rows.append(
            {"imdb_id": item.imdb_id, "kind": item.kind, "title": item.title, **artwork, **details}
        )
        time.sleep(pause)  # stay far below TMDB's rate limit (~40 requests per second)
    return pd.DataFrame(rows, columns=ARTWORK_COLUMNS).astype(
        {"runtime_minutes": "Int64", "seasons": "Int64"}
    )


def download_images(artwork: pd.DataFrame, out_dir: Path) -> int:
    """Save posters and backdrops as out_dir/{posters,backdrops}/<imdb_id>.jpg.

    Files that already exist are skipped, so a second run only fills the gaps.
    Returns the number of files downloaded in this run.
    """
    jobs = [("posters", "poster_path", POSTER_SIZE), ("backdrops", "backdrop_path", BACKDROP_SIZE)]
    downloaded = 0
    for folder, column, size in jobs:
        (out_dir / folder).mkdir(parents=True, exist_ok=True)
        for imdb_id, path in zip(artwork["imdb_id"], artwork[column], strict=True):
            target = out_dir / folder / f"{imdb_id}.jpg"
            if not path or target.exists():
                continue
            with urllib.request.urlopen(
                image_url(path, size), timeout=30, context=SSL_CONTEXT
            ) as resp:
                target.write_bytes(resp.read())
            downloaded += 1
    return downloaded
