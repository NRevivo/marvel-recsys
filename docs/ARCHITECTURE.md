# Architecture

How the code fits together. The reasoning behind the models and the evaluation is in
[METHODOLOGY.md](METHODOLOGY.md).

## Data flow

```mermaid
flowchart TD
  raw["MovieLens-32M, IMDb, TMDB"] --> data["data/: catalog, ratings, release dates"]
  curated["resources/marvel/: titles, characters, style"] --> data
  data --> protocol["evaluation/protocol: time split, availability"]
  curated --> features["features/: content vectors"]
  protocol --> models["models/: fit, recommend"]
  features --> models
  models --> export["export: model file"] --> serving["serving/: picks in, titles out"] --> api["api/: FastAPI"]
  models --> t0t1["evaluation/evaluator: T0, T1"]
  models --> rolling["evaluation/rolling: monthly refits"]
  data --> api
  api --> app["frontend/: React app"]
```

The app gets every title and recommendation from the API ([API.md](API.md)), which runs the inference module
on the model file ([SERVING.md](SERVING.md)).

## Main idea: one interface

Every model has `fit(ratings)` and `recommend(user_id, k)`, returning films best first and never a
film the user already rated. The evaluators know only this interface, so every model is measured
the same way. `src/recsys/pipeline.py` builds all of them from `configs/`; adding a model is one
entry in `build_models`.

## Modules (`src/recsys/`)

| Module | Role |
|---|---|
| `data/catalog`, `data/imdb` | Curated lists → one table, joined by IMDb id. The build stops if an id does not match IMDb's title list. |
| `data/ratings`, `data/split` | Marvel ratings out of MovieLens (DuckDB), activity rules, global time split. |
| `data/release_dates` | Release dates from TMDB, checked against Wikidata. |
| `data/artwork`, `data/cast`, `data/app_catalog` | Posters, main characters and the catalog file for the app. |
| `features/content` | One vector per title: style, genres and characters, each block scaled to unit length. |
| `features/related` | Titles close to one title, for its page. Not used by the recommender. |
| `models/popularity`, `bias`, `content`, `item_knn` | Baselines. |
| `models/mf` | Matrix factorization in NumPy, SGD and ALS. |
| `models/torch_mf` | Matrix factorization in PyTorch, MSE and BPR. |
| `models/two_tower` | Two-Tower model in PyTorch. `scores_from_history` scores a user from a list of liked films, without training. |
| `models/calibration`, `models/hybrid` | Platt scaling and the hybrid. |
| `models/gated_hybrid` | Rejected experiment: fixed hybrid and Two-Tower mixed by a gate. Not in `build_models`. |
| `evaluation/metrics`, `evaluator`, `protocol` | Metrics, the T0 / T1 evaluation, what each model may see. |
| `evaluation/rolling` | Monthly refits, daily eligibility, clustered errors. |
| `evaluation/errors` | Error analysis from saved lists: random reference, taste diversity, per-film table. |
| `evaluation/final` | Statistics, verdict and file lock of the final evaluation. |
| `evaluation/beyond_accuracy` | Personalization, diversity, coverage, novelty and exposure of a set of lists. |
| `evaluation/hybrid_tuning` | Calibration and weight search on the tuning window. |
| `export` | Fitted hybrid → model file. Refuses a training cutoff inside the test set. |
| `serving/artifact`, `serving/scorer` | Model file format and inference for picks. NumPy only, imports nothing else from the project. |
| `serving/page` | The "For you" page: hero, shelves, no repeats, explanations. Does not change scores. NumPy only. |
| `api/app`, `api/schemas`, `api/catalog` | FastAPI routes and errors, request and response types, titles and search. |
| `api/__main__`, `api/healthcheck` | Start command and health check of the container. |
| `pipeline` | Shared setup: data, model registry, rolling steps. Refuses a rolling window that reaches the test set. |
| `compute` | Runs heavy jobs within limits. |

## Hybrid

- `HybridComponents` holds MF (ALS), bias, content and popularity, fitted once on the same table
  and shared by every hybrid variant.
- `blend` computes the score as named parts that add up to the total. Tuning and evaluation use
  the same function. `serving/scorer` repeats the formula in NumPy so it needs no training code; a
  test and the parity script keep the two equal.
- `HybridRecommender.contributions(user_id)` returns those parts per film: the explanation of a
  recommendation.
- `configs/hybrid.yaml` is written by `scripts/tune_hybrid.py`.

## Scripts

| Script | What it does |
|---|---|
| `build_catalog`, `build_ratings`, `build_release_dates` | Prepare the data. |
| `fetch_artwork`, `fetch_cast`, `export_app_catalog` | Prepare the app's artwork, cast and catalog. |
| `show_neighbors` | Nearest titles by content, a sanity check. |
| `run_experiments` | Trains the predefined MF and Two-Tower experiments and compares them with `reports/reference/`. |
| `tune_hybrid` | Fits calibration and weights. |
| `evaluate` | T0 and T1 tables and the ablation. |
| `analyze_errors`, `plot_errors` | Where the frozen hybrid is right and wrong, on validation ([ERROR_ANALYSIS.md](ERROR_ANALYSIS.md)). |
| `summarize_final` | Validation next to test, from the saved results ([FINAL_RESULTS.md](FINAL_RESULTS.md)). |
| `final_evaluation` | The final evaluation: freeze, rehearsal on validation, one test run. |
| `evaluate_rolling` | Rolling table, ablation and calibration check. |
| `tune_two_tower` | Chooses the Two-Tower variant on the tuning window, writes `configs/two_tower.yaml`. |
| `evaluate_picks` | Simulated onboarding: users known only by 1, 3 or 5 picks. |
| `evaluate_gate` | Gated hybrid experiment, stage by stage, stops at the first failed stage. |
| `plot_gate` | Its figures, from the saved numbers. |
| `export_model` | Trains the fixed hybrid and writes the model file. |
| `check_serving_parity` | Inference against the offline hybrid, and fold-in against retraining. |
| `evaluate_personalization`, `plot_personalization` | Why lists look alike, and the proposed shelves ([PERSONALIZATION.md](PERSONALIZATION.md)). |
| `benchmark_serving` | Latency, size, loading time and memory of the inference. |
| `benchmark_api` | HTTP latency, and every returned page against the inference module. |
| `build_deploy` | Builds the folder for the web host ([DEPLOYMENT.md](DEPLOYMENT.md)). Uploads nothing. |
| `benchmark_container` | Checks and measurements of the Docker image ([DOCKER.md](DOCKER.md)). |

Heavy scripts go through `compute.run_jobs`: one job at a time in its own process, at most 2
threads, low priority, a time limit, and a guard that stops a job on excess CPU or memory pressure.
A lock prevents two heavy scripts from running together. Results are written to a temporary file and
renamed, so an interrupted job is never mistaken for a finished one.

## Frontend (`frontend/`)

React, TypeScript, Tailwind and React Router, without a state library. The types in `src/api/schema.d.ts`
are generated from the API, `src/api/client.ts` is the only file that calls it, and the catalog is
loaded once when the app opens. `src/data/feed.ts` and `reasons.ts` turn the API's page into shelves
and sentences. The visitor's library (Watchlist, Watched, Favorites, Not interested) stays in the browser:
`src/data/library.ts` holds its rules, one mark per title and an optional rating for a watched one. Ratings are not sent to the API. The models do all the ranking. When a title has no image, a colored card is shown. See
[frontend/README.md](../frontend/README.md).

## Tests

`tests/` covers the metrics on hand-computed cases, leakage rules (split, availability, rolling
eligibility), gradients against finite differences, convergence, the hybrid's formula and fallbacks,
the resource limits, serving parity and cold-start cases, and agreement between configs and reported results.
