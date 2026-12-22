"""Release dates for the catalog, from TMDB, cross-checked against Wikidata.

Definition (used by the evaluation protocol to decide when a title exists):
- film:   the earliest THEATRICAL release anywhere (TMDB release types 2 "limited" and
          3 "theatrical"). Festival and world premieres (type 1) do not count: the public
          could not watch the film yet. Digital/physical/TV (4-6) come later and are ignored.
- series: TMDB `first_air_date` (first episode).

Why the earliest country and not the US date: a title is available once part of the public
could watch it, and MovieLens raters are not only in the US. The US theatrical date is kept
too, for reference.

Why not the first MovieLens rating: MovieLens accepts ratings of films before their release
(Thor: Love and Thunder has ratings from before 2022-07-08), so it is not a release date.

Second source: Wikidata "publication date" (P577), the earliest value. It mixes premieres
and releases, so it is only a check: titles where the sources differ by more than a week are
listed for a manual look (`flag_disagreements`).
"""

import json
import ssl
import time
import urllib.parse
import urllib.request

import certifi
import pandas as pd

from recsys.data.artwork import build_request, get_json

THEATRICAL_TYPES = {2, 3}
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


def pick_film_dates(release_dates_response: dict) -> dict:
    """Earliest theatrical date anywhere, and the earliest US theatrical date (None if none).

    `release_dates_response` is TMDB /movie/{id}/release_dates:
    {"results": [{"iso_3166_1": "US", "release_dates": [{"release_date": "...", "type": 3}]}]}
    """
    earliest, earliest_us = None, None
    for country in release_dates_response.get("results", []):
        for entry in country.get("release_dates", []):
            if entry.get("type") not in THEATRICAL_TYPES:
                continue
            day = entry["release_date"][:10]
            earliest = day if earliest is None else min(earliest, day)
            if country.get("iso_3166_1") == "US":
                earliest_us = day if earliest_us is None else min(earliest_us, day)
    return {"release_date": earliest, "us_release_date": earliest_us}


def fetch_tmdb_dates(titles: pd.DataFrame, credential: str, pause: float = 0.05) -> pd.DataFrame:
    """One row per title: release_date, us_release_date (films only), from TMDB.

    `titles` needs imdb_id, kind, tmdb_id (TMDB's id for the title, from artwork.parquet).
    """
    rows = []
    for title in titles.itertuples():
        if title.kind == "film":
            response = get_json(
                build_request(f"/movie/{int(title.tmdb_id)}/release_dates", credential)
            )
            dates = pick_film_dates(response)
        else:
            details = get_json(build_request(f"/tv/{int(title.tmdb_id)}", credential))
            dates = {"release_date": details.get("first_air_date") or None, "us_release_date": None}
        rows.append({"imdb_id": title.imdb_id, **dates})
        time.sleep(pause)  # far below TMDB's rate limit
    return pd.DataFrame(rows)


def fetch_wikidata_dates(imdb_ids: list[str]) -> pd.DataFrame:
    """Earliest Wikidata publication date (P577) per IMDb id (P345); missing ids are absent."""
    values = " ".join(f'"{imdb_id}"' for imdb_id in imdb_ids)
    # Only values known to the day (precision 11): many titles also carry a year-only value
    # stored as January 1st. Series use "start time" (P580) instead of P577.
    query = f"""
        SELECT ?imdb (MIN(?date) AS ?earliest) WHERE {{
          VALUES ?imdb {{ {values} }}
          VALUES ?property {{ p:P577 p:P580 }}
          ?item wdt:P345 ?imdb ; ?property ?statement .
          ?statement ?valueProperty ?valueNode .
          VALUES (?property ?valueProperty) {{
            (p:P577 psv:P577) (p:P580 psv:P580)
          }}
          ?valueNode wikibase:timeValue ?date ; wikibase:timePrecision 11 .
        }} GROUP BY ?imdb"""
    url = f"{WIKIDATA_SPARQL}?{urllib.parse.urlencode({'query': query, 'format': 'json'})}"
    # Wikidata asks automated clients for a descriptive User-Agent.
    request = urllib.request.Request(url, headers={"User-Agent": "marvel-recsys-release-dates/1.0"})
    with urllib.request.urlopen(request, timeout=60, context=SSL_CONTEXT) as response:
        bindings = json.load(response)["results"]["bindings"]
    return pd.DataFrame(
        [
            {"imdb_id": row["imdb"]["value"], "wikidata_date": row["earliest"]["value"][:10]}
            for row in bindings
        ],
        columns=["imdb_id", "wikidata_date"],
    )


def flag_disagreements(dates: pd.DataFrame, max_days: int = 7) -> pd.DataFrame:
    """Rows where TMDB and Wikidata differ by more than `max_days` (or one is missing)."""
    tmdb = pd.to_datetime(dates["release_date"])
    wikidata = pd.to_datetime(dates["wikidata_date"])
    gap = (tmdb - wikidata).dt.days.abs()
    return dates[gap.isna() | (gap > max_days)].assign(gap_days=gap)


def load_release_dates(path, imdb_ids: pd.Index) -> pd.Series:
    """release_date (Timestamp) per imdb_id from the committed, verified file.

    Fails if a catalog title is missing or a date does not parse: a title without a date
    would silently count as always available.
    """
    table = pd.read_csv(path, dtype={"imdb_id": str})
    if table["imdb_id"].duplicated().any():
        raise ValueError("release_dates.csv has duplicate imdb_ids")
    dates = pd.to_datetime(table.set_index("imdb_id")["release_date"], format="%Y-%m-%d")
    missing = imdb_ids.difference(dates.index)
    if not missing.empty or dates.isna().any():
        raise ValueError(f"Release date missing for: {missing.tolist()}")
    return dates.loc[imdb_ids]
