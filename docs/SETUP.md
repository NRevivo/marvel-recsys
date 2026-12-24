# From a clean clone to a running server

Git has the code and the hand-made Marvel files. It does not have the ratings, the title catalog of the
app, the artwork or the trained model: their licenses or size do not allow it (see [Licenses](#licenses)).
This page creates them. Without them, `docker compose build` stops at a missing file.

## You need

- [uv](https://docs.astral.sh/uv/) (it installs Python 3.12) and Docker.
- About 1.5 GB of free disk space for the data, and more for the Python packages.
- A free TMDB API key ([how to get one](https://developer.themoviedb.org/docs/getting-started)). Read
  the TMDB terms below first.

## 1. Code and packages

```bash
git clone https://github.com/NRevivo/marvel-recsys.git
cd marvel-recsys
uv sync
git config core.hooksPath .githooks
```

## 2. Download the data

| Download | From | Put it in |
|---|---|---|
| `ml-32m.zip` | [GroupLens](https://grouplens.org/datasets/movielens/32m/) | unzip to `data/raw/ml-32m/` |
| `title.basics.tsv.gz`, `title.ratings.tsv.gz` | [IMDb](https://datasets.imdbws.com/) | `data/raw/imdb/`, still zipped |

Create a file `.env` in the main folder (git ignores it) with one line: `TMDB_API_KEY=` and your key.

## 3. Build everything

In this order; each step reads the files of the one before.

| Command | Writes | Took |
|---|---|---|
| `uv run python scripts/build_catalog.py` | `data/processed/catalog.parquet`: 82 films, 36 series | 18 s |
| `uv run python scripts/build_ratings.py` | `data/processed/marvel_ratings.parquet`: 696,185 ratings | 3 s |
| `uv run python scripts/fetch_artwork.py` | `data/processed/artwork.parquet`, `data/images/`: 236 images | 3 min |
| `uv run python scripts/export_app_catalog.py` | `data/processed/app_catalog.json`: 118 titles | 2 s |
| `uv run python scripts/export_model.py` | `artifacts/hybrid-2022-07-01/` | 2.5 min |

The model needs only the first two and the last step. The title catalog needs the TMDB steps. No step
scores the test set; the model is trained on ratings from before it.

## 4. Name your model version

The last command prints the version of the model, a hash of all its numbers. The Dockerfile names
`2022-07-01-1de808e2a2`, the model behind the reported results. **You will get another one:** in our test
`2022-07-01-860c6af2ef`. So build with your version:

```bash
docker compose build --build-arg MODEL_VERSION=<the printed version>
```

Without this, the build stops with "Expected model …, found …". That is the protection against shipping
the wrong model.

Why it differs: the reported model was trained when ratings given in the same second had no fixed order in
the file. The order is fixed now, but it changes the order of additions, and so the last digits. In our
test the scores differed by less than 1e-14, and all 1,752 checked pages and full rankings were identical.
Yours can differ more if IMDb has changed a genre since, or on another processor or library version.

## 5. Run

```bash
docker compose up
```

Then open http://127.0.0.1:8000/docs. Without Docker: `uv run uvicorn recsys.api.app:app`.

## Tested

On 2026-12-24, on an Apple Silicon Mac, from a new clone in an empty folder with only the raw MovieLens
and IMDb files and a TMDB key: every step ran, the container was built and passed all the
checks of `scripts/benchmark_container.py`. The raw files were already on the computer, so the two
downloads themselves were not part of the test.

## Licenses

This is a summary, not legal advice. Read the terms before you use or publish anything.

| Source | Used for | What the terms say | In git? |
|---|---|---|---|
| [MovieLens 32M](https://files.grouplens.org/datasets/movielens/ml-32m-README.html) | Ratings that train the model | Research use with citation. No commercial use without permission. Sharing it, or a transformed version, only under the same terms | No. The model is not in git either |
| [IMDb datasets](https://developer.imdb.com/non-commercial-datasets/) | Ids, genres, rating, votes | Personal and non-commercial use | No |
| [TMDB](https://www.themoviedb.org/api-terms-of-use) | Posters, backdrops, overviews, runtimes, release dates | Non-commercial, with the TMDB logo and notice. No storing for more than 6 months | Only release dates (`resources/marvel/release_dates.csv`) |
| Film artwork | Posters and backdrops | Belongs to the studios | No |

**Open question about TMDB.** Its terms (read on 2026-12-24) also forbid using the API or its content in
connection with an application based on machine learning. This project is one. Until TMDB gives written
permission, do not publish the app with TMDB content, and do not share the Docker image: it contains
the overviews.

Do not commit anything from `data/` or `artifacts/`; `.gitignore` blocks both.
