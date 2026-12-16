# Marvel Movie Recommender

An end-to-end recommender for Marvel films that combines **what real users rated**
(MovieLens-32M) with **what the films are like** (style, heroes, genres).

The model path goes from a popularity baseline up to a deep learning model, and every
model is measured on the same split with the same metrics:

| Stage | Model | Status |
|---|---|---|
| 1 | Popularity + bias baseline | ⏳ |
| 2 | Content-based (style vectors, cosine) | ⏳ |
| 3 | Item-based collaborative filtering | ⏳ |
| 4 | Matrix factorization from scratch (NumPy SGD) | ⏳ |
| 5 | Matrix factorization in PyTorch + tuning | ⏳ |
| 6 | Hybrid (content + CF) | ⏳ |
| 7 | Two-Tower model (PyTorch) | ⏳ |

Models are served through **FastAPI** and a **mobile-first React app** where a new user
picks a few heroes or films and gets recommendations immediately (cold start via onboarding).

> 🚧 **In progress — Stage 0:** repo setup, Marvel catalog, filtering MovieLens-32M, EDA.

## Results

_Filled in as each stage lands. Main metric: NDCG@5 (also NDCG@10, Precision/Recall@K,
RMSE for rating models). Temporal per-user split, full ranking over unseen items._

## Project structure

```
configs/            experiment configs (YAML): model, hyperparameters, K, α
data/               raw + processed data — NOT in git
resources/marvel/   hand-made: marvel_movies.csv, heroes.json, style_scores.csv
notebooks/          EDA only
src/recsys/
  data/             loading, Marvel filtering, split
  features/         content / style vectors
  models/           popularity, bias, content, item_knn, mf_numpy, mf_torch, hybrid, two_tower
  evaluation/       metrics + one evaluator for all models
  serving/          FastAPI app
frontend/           React + Vite, mobile-first
scripts/            train.py, evaluate.py
tests/              pytest
```

## Setup

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you).

```bash
uv sync                      # creates .venv with all dependencies
git config core.hooksPath .githooks   # enable repo git hooks
uv run pytest                # tests
uv run ruff check .          # lint
uv run jupyter lab           # notebooks
```

## Data

This project uses **MovieLens-32M** from GroupLens. The data is not redistributed here
(see the [MovieLens license](https://files.grouplens.org/datasets/movielens/ml-32m-README.html)).

1. Download `ml-32m.zip` from https://grouplens.org/datasets/movielens/
2. Unzip it into `data/raw/` so you have `data/raw/ml-32m/ratings.csv`, `movies.csv`, `links.csv`, …
3. Record the download date here: **Downloaded: _YYYY-MM-DD_**

Only ratings of Marvel films (and users with ≥ 5 Marvel ratings) are kept; the filtered
result is written to `data/processed/` as Parquet.

> F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and Context.
> ACM Transactions on Interactive Intelligent Systems 5, 4, Article 19.

## Disclaimer

Fan/portfolio project, not affiliated with or endorsed by Marvel or Disney. No official
logos or character art are used.
