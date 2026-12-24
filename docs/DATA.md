# Data

Where every number comes from, what is in git and what is not.

## Download and build

This project uses **MovieLens-32M** from GroupLens. The data is not redistributed here
(see the [MovieLens license](https://files.grouplens.org/datasets/movielens/ml-32m-README.html)).

1. Download `ml-32m.zip` from https://grouplens.org/datasets/movielens/
2. Unzip it into `data/raw/` so you have `data/raw/ml-32m/ratings.csv`, `movies.csv`, `links.csv`, …

This project uses the release generated on 2023-10-13 (ratings up to 2023-10-12).

### IMDb ratings

Aggregate IMDb ratings (average and vote count per title) come from IMDb's official
[non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/), used under
their personal, non-commercial terms. Download `title.ratings.tsv.gz` and `title.basics.tsv.gz`
into `data/raw/imdb/`. The titles file is used to check every hand-written IMDb id.
Information courtesy of IMDb (https://www.imdb.com). Used with permission.

### Marvel catalog

Two hand-made lists in `resources/marvel/`:

- `marvel_movies.csv`: theatrical feature films based on Marvel Comics characters, from any
  studio, animated films included.
- `marvel_series.csv`: Marvel series from 2013 on for teens and adults, live action or
  animated. Kids' shows, short-form series and documentaries are out.

MovieLens has no Marvel series, so series enter through their content features and IMDb
ratings only; collaborative filtering and the evaluation use MovieLens films. Titles are
matched by IMDb id, never by title, and every id is checked against IMDb's title list:

```bash
uv run python scripts/build_catalog.py   # writes data/processed/catalog.parquet
uv run python scripts/build_ratings.py   # writes data/processed/marvel_ratings.parquet
```

These two are all the experiments need. The release dates are already in the repository;
`scripts/build_release_dates.py` refreshes them (it needs a TMDB key and the artwork table).

Only ratings of Marvel films are kept (696,185 ratings, 97,617 users, 72 films). The activity
rules (users with at least 5 ratings, films with at least 50, repeated until both hold) are
applied at evaluation time to the training history only: 591,563 training ratings (after dropping
ratings given before a film's release) become 483,802 (34,934 users, 60 films; the other 12 films
have no rating before the cutoff).

### Release dates and artwork

Release dates come from TMDB and are checked against Wikidata. The app shows TMDB posters and
backdrops, which are downloaded locally and never committed. Put a TMDB key in `.env`, then:

```bash
uv run python scripts/fetch_artwork.py        # posters and details -> data/
uv run python scripts/fetch_cast.py           # main characters and portraits -> data/
uv run python scripts/export_app_catalog.py   # the catalog the API serves
```

With `--without-tmdb` the second command needs no key and no artwork ([docs/SETUP.md](SETUP.md#without-tmdb)).
This product uses the TMDB API but is not endorsed or certified by TMDB.

EDA (`notebooks/01_eda.ipynb`, activity rules applied over the whole timeline): the data is dense
(20% of user-film pairs are rated), the top 10 films hold 35% of ratings, 47% of ratings are ≥ 4, and nearly all ratings were given
from 2015 on.

## Content features

Each title gets a vector from three blocks, each scaled to unit length before they are joined:
style scores (8 features, 0 to 3, drafted against the anchor titles below and
reviewed by hand, `resources/marvel/style_scores.csv`),
IMDb genres, and characters (`resources/marvel/characters.json`). Each character, shared hero
identity (Captain America, Spider-Man), team and villain lists its titles with a role: lead,
major, supporting or cameo.

Style scores were rated against anchor titles picked before anything else was rated:

| Feature | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| action | Agatha All Along | WandaVision | Ant-Man | Avengers: Infinity War |
| humor | Logan | Captain America: The Winter Soldier | Iron Man | Guardians of the Galaxy |
| drama | Ant-Man | Iron Man | Captain America: Civil War | Logan |
| dark_tone | Ant-Man | Iron Man | Captain America: Civil War | Logan |
| cosmic | Daredevil (2015) | Spider-Man: Homecoming | The Avengers | Guardians of the Galaxy |
| stakes | Daredevil (2015) | Spider-Man: Homecoming | The Avengers | Avengers: Infinity War |
| team | Iron Man | Ant-Man and the Wasp | The Fantastic Four: First Steps | Avengers: Endgame |
| mystic | Iron Man | Thor | Blade | Doctor Strange |

```bash
uv run python scripts/show_neighbors.py "Logan (2017)"   # nearest titles by content
```

## Citation

> F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and Context.
> ACM Transactions on Interactive Intelligent Systems 5, 4, Article 19.
