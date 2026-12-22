"""Fetch and verify a release date for every catalog title.

Writes resources/marvel/release_dates.csv.

Sources (see src/recsys/data/release_dates.py for the definition):
- TMDB (primary): earliest theatrical release anywhere (types 2-3, premieres excluded);
  first air date for series. Needs TMDB_API_KEY in .env and data/processed/artwork.parquet
  (scripts/fetch_artwork.py) for TMDB ids.
- Wikidata (check): earliest day-precision publication / start date.

Every title where the two sources differ by more than 7 days, or Wikidata has no date, must
have a note in MANUAL_CHECKS saying why the TMDB date stands; the script stops otherwise, so a
new title cannot enter the file unchecked. The output is committed: release dates are facts
the evaluation protocol depends on, and it must not need an API key to run.

Usage: uv run python scripts/build_release_dates.py
"""

import sys
from pathlib import Path

import pandas as pd
import yaml

from recsys.data.artwork import read_tmdb_credential
from recsys.data.release_dates import fetch_tmdb_dates, fetch_wikidata_dates, flag_disagreements

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = REPO_ROOT / "resources" / "marvel" / "release_dates.csv"

# Reviewed 2026-12-21. "W" = Wikidata's earliest day-precision value.
MANUAL_CHECKS = {
    "tt0848228": (
        "TMDB right: theatrical from 2012-04-25 abroad, US 2012-05-04; W 2011-07-15 is "
        "not a release"
    ),
    "tt1211837": (
        "TMDB right: 2016-10-25 abroad, US 2016-11-04; W 2016-07-08 is an old scheduled date"
    ),
    "tt3896198": "TMDB right: 2017-04-25 abroad, US 2017-05-05; W 2017-04-10 is the Tokyo premiere",
    "tt3501632": (
        "TMDB right: 2017-10-24 abroad, US 2017-11-03; W 2017-07-28 is the old scheduled date"
    ),
    "tt10872600": (
        "TMDB right: 2021-12-15 abroad, US 2021-12-17; W 2021-07-16 was the planned date "
        "before delays"
    ),
    "tt9419884": (
        "TMDB right: 2022-05-04 abroad, US 2022-05-06; W 2021-05-06 was the planned date "
        "before delays"
    ),
    "tt10648342": "TMDB right: 2022-07-06 abroad, US 2022-07-08; W 2021-10-28 was the planned date",
    "tt6791350": "TMDB right: 2023-05-03 abroad, US 2023-05-05; W 2023-04-22 is the Paris premiere",
    "tt10676048": "TMDB right: 2023-11-08 abroad, US 2023-11-10; W 2023-02-16 was the planned date",
    "tt6263850": "TMDB right: 2024-07-24 abroad, US 2024-07-26; W 2024-05-03 was the planned date",
    "tt3315342": (
        "TMDB right: 2017-02-28 abroad, US 2017-03-03; W 2017-02-17 is the Berlinale premiere"
    ),
    "tt6565702": "TMDB right: 2019-06-05 abroad, US 2019-06-07; W 2019-02-13 was the planned date",
    "tt5108870": "TMDB right: 2022-03-30 abroad, US 2022-04-01; W 2022-01-26 was the planned date",
    "tt8790086": "TMDB right: 2024-12-11 abroad, US 2024-12-13; W 2024-08-30 was the planned date",
    "tt0120667": (
        "TMDB earliest theatrical 2005-06-29 abroad, US 2005-07-08 (= W); far from any cutoff"
    ),
    "tt0187738": "TMDB 2002-03-22 (US); W 2002-03-12 is a premiere; far from any cutoff",
    "tt0098141": "TMDB 1989-10-05 (first country); W 1989-10-19; far from any cutoff",
    "tt1071875": (
        "TMDB lists a 2011-12-10 theatrical entry, wide release was 2012-02; unverified, "
        "but either date is 9+ years before any cutoff"
    ),
    "tt2245084": "TMDB 2014-10-24 abroad, US 2014-11-07 (= W); far from any cutoff",
    "tt9362722": "TMDB right: 2023-05-31 abroad, US 2023-06-02; W 2022-10-07 was the planned date",
    "tt10266874": "Series, first episode 2020-10-16 (Hulu); no Wikidata day-precision date",
    "tt9811316": "Series, first episode 2021-11-17 (Hulu); no Wikidata day-precision date",
}


def main() -> None:
    config = yaml.safe_load((REPO_ROOT / "configs" / "data.yaml").read_text())
    processed_dir = REPO_ROOT / config["processed_dir"]
    catalog = pd.read_parquet(
        processed_dir / "catalog.parquet", columns=["imdb_id", "kind", "title"]
    )
    artwork = pd.read_parquet(processed_dir / "artwork.parquet", columns=["imdb_id", "tmdb_id"])
    titles = catalog.merge(artwork, on="imdb_id", how="left", validate="one_to_one")
    if titles["tmdb_id"].isna().any():
        sys.exit(f"No TMDB id for: {titles.loc[titles.tmdb_id.isna(), 'title'].tolist()}")

    tmdb = fetch_tmdb_dates(titles, read_tmdb_credential(REPO_ROOT / ".env"))
    wikidata = fetch_wikidata_dates(titles["imdb_id"].tolist())
    dates = (
        titles.drop(columns="tmdb_id")
        .merge(tmdb, on="imdb_id")
        .merge(wikidata, on="imdb_id", how="left")
    )
    if dates["release_date"].isna().any():
        sys.exit(f"No TMDB date for: {dates.loc[dates.release_date.isna(), 'title'].tolist()}")

    flagged = set(flag_disagreements(dates)["imdb_id"])
    unchecked = flagged - set(MANUAL_CHECKS)
    if unchecked:
        sys.exit(f"Sources disagree, add a MANUAL_CHECKS note for: {sorted(unchecked)}")
    dates["check"] = [
        MANUAL_CHECKS[imdb_id] if imdb_id in flagged else "TMDB and Wikidata agree within 7 days"
        for imdb_id in dates["imdb_id"]
    ]
    dates.to_csv(OUTPUT_PATH, index=False)
    print(f"Wrote {len(dates)} titles to {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(f"Sources agree: {len(dates) - len(flagged)}; checked by hand: {len(flagged)}")


if __name__ == "__main__":
    main()
