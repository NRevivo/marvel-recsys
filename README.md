# Marvel Movie Recommender

An end-to-end recommender for Marvel films that combines **what real users rated**
(MovieLens-32M) with **what the films are like** (style, characters, genres).

The model path goes from a popularity baseline up to a deep learning model, and every
model is measured on the same split with the same metrics:

| Stage | Model | Status |
|---|---|---|
| 1 | Popularity + bias baseline | ✅ popularity, bias at stage 3 |
| 2 | Content-based (style vectors, cosine) | ✅ |
| 3 | Item-based collaborative filtering | ✅ |
| 4 | Matrix factorization from scratch (NumPy SGD, ALS as a reference) | ✅ |
| 5 | Matrix factorization in PyTorch: explicit (MSE) and implicit (BPR) | ✅ |
| 6 | Hybrid (content + CF): fixed and adaptive weights | ✅ |
| 7 | Two-Tower model (PyTorch) | ✅ |

Models will be served through **FastAPI** and a **mobile-first React app** where a new user
picks a few heroes or films and gets recommendations immediately (cold start via onboarding).

> 🚧 **In progress:** stages 0-7 are built and measured on validation (catalog, evaluation
> framework, popularity, content, bias baseline, item-based CF, matrix factorization in NumPy and
> PyTorch, hybrid, Two-Tower). Stage 8 has started: the model file and the inference module are
> ready ([docs/SERVING.md](docs/SERVING.md)), with an API ([docs/API.md](docs/API.md)) in a
> container ([docs/DOCKER.md](docs/DOCKER.md)); connecting the app is next. The test set was scored once,
> with a [protocol fixed in advance](docs/FINAL_EVALUATION.md): [final results](docs/FINAL_RESULTS.md).

## Results (validation set)

Main metric: NDCG@5 (also NDCG@10, Precision/Recall@K, RMSE for rating models). Full
ranking over all films the user has not rated.

**Split:** one global time cutoff, not per user: train before 2021-07-01, validation until
2022-07-01, test after. A per-user split would let the model train on ratings given after
other users' test ratings. The activity rules (users ≥ 5 ratings, films ≥ 50) are applied to
the training history only, so no user is kept because of ratings they gave later. Users are
evaluated if they pass those rules and liked at least one film after the cutoff; new users are
the onboarding case and are counted apart.

**Three views of the same ranking.** Twelve films in the catalog have no rating before the
cutoff (No Way Home, Shang-Chi, Black Widow and others), and they are the films validation users
liked most. A rating-based model cannot recommend a film it never saw rated, so every model is
also scored on *warm* films (with training ratings) and on *cold* ones (recall of liked cold films
inside the full top 5).

**Only titles that exist can be recommended.** Every catalog title has a verified release date
(TMDB's earliest theatrical release, checked against Wikidata; `resources/marvel/release_dates.csv`).
Ratings given before a film's release (513 "hype" ratings) are dropped. Two scenarios are
reported, with the same fitted models:

- **T0 (main): a real-time list.** It is built at the cutoff, so it can only hold films released
  by then (60 of 72). Films released later in the window (No Way Home, Shang-Chi) are removed
  from the lists and from what counts as a hit. Limitation: no cold-start case is left, so
  content's strength on new films does not show.
- **T1: a list shown through the whole window.** Films released before the window ends count
  (67 of 72). It assumes the release schedule is known in advance and that the list is not
  refreshed, so it recommends films before they exist. It mostly measures who can rank new
  films: only content can.

| Model | T0 NDCG@5 | T0 NDCG@10 | T0 R@5 | T1 NDCG@5 | T1 cold R@5 | RMSE |
|---|---|---|---|---|---|---|
| Popularity (count of ratings ≥ 4) | 0.356 | 0.445 | 0.434 | 0.179 | 0 | - |
| Bias baseline (μ + user bias + film bias) | 0.491 | 0.561 | 0.582 | 0.247 | 0 | 0.790 |
| Content-based (characters, weighted by role) | 0.315 | 0.376 | 0.359 | 0.348 | 0.450 | - |
| Item-based CF (bias residuals, K = 30) | 0.470 | 0.534 | 0.561 | 0.236 | 0 | 0.786 |
| MF, NumPy, SGD (k = 32) | 0.523 | 0.587 | 0.606 | 0.264 | 0 | **0.764** |
| MF, NumPy, ALS (same objective) | 0.521 | 0.588 | 0.608 | 0.264 | 0 | 0.765 |
| MF, PyTorch, MSE | 0.517 | 0.581 | 0.601 | 0.261 | 0 | 0.765 |
| MF, PyTorch, BPR (pairwise) | 0.509 | 0.575 | 0.589 | 0.254 | 0 | - |
| **Hybrid, fixed weights** | **0.528** | **0.594** | 0.610 | **0.538** | **0.849** | - |
| Hybrid, adaptive weights | 0.518 | 0.583 | **0.611** | 0.532 | 0.845 | - |
| Two-Tower | 0.514 | 0.579 | 0.599 | 0.440 | 0.423 | - |

_Validation set. T0: 771 users, 60 films. T1: 1,357 users, 67 films. Test numbers are filled
once, at the end. More than 110 settings have touched validation across the models of stages 1-5,
so validation scores are optimistic. The hybrid's weights and the Two-Tower's design were chosen
on an earlier window (2018-07 to 2019-07), not on validation._

**Content-based:** wins on T1 only because it can recommend new films (cold recall 0.45). On
films with ratings it is the weakest personalized model. Its weights were chosen on validation
(character block only; villains and teams switched off).

**Bias baseline:** predicts a rating as the global mean plus how generous the user is plus how
well the film is liked. A strong ranker: popularity rewards old films that had decades to
collect ratings, while the film bias is per rating.

**Item-based CF:** "people who liked X more than expected also liked Y more than expected",
on rating residuals after the bias baseline. It makes the lists far more personal but ranks
worse than the bias baseline: the neighbor term helps predict *how much* a user likes a film
they watched, but is close to chance at predicting *which* films they watch next.

**Matrix factorization:** the bias baseline plus a learned taste vector per user and per film,
trained from scratch in NumPy with hand-derived gradients. A first version stopped training on
a flat stretch of the loss, before the taste vectors had grown. The fix: stop only after a
minimum number of epochs and when the loss has not improved for several epochs, and halve the
learning rate at each such plateau (a constant step leaves SGD bouncing around the minimum).
To check it, the same objective is also solved with alternating least squares (ALS), which
solves it exactly one block at a time and reaches a point where the gradient is ~0. SGD ends
0.6% above ALS in loss and ranks the same. The predefined search (k 8 or 32, λ 0.02 or 0.1)
was then redone with 3 seeds: k 32, λ 0.1, +0.031 ± 0.008 NDCG@5 over the bias baseline on
T0, stable across seeds (± 0.0006). λ 0.02 overfits (training RMSE 0.15, validation 0.79).
The learned film vectors make sense: Winter Soldier's nearest film is Civil War.

**MF in PyTorch:** the same model with autograd (its gradient is tested against the NumPy
one) and two losses. MSE gives the same result as NumPy. **BPR** learns order instead of
ratings: a liked film should score above a film the user did not rate. Its negative films are
only films already released when the user gave the rating, so it never learns that people
"avoid" films that did not exist yet. BPR with every rating as a positive ranks below the bias
baseline (it learns what people watch, including films they rate low); with liked films (≥ 4)
as positives it is level with the MSE models, not better. With 60 films most users have seen,
there is little "which film" signal for BPR to add.

**Hybrid:** matrix factorization ranks the films people have rated, content ranks the new ones.
Their scores are on different scales, so each is standardized per user and then turned into a
probability that the user likes the film (Platt scaling). Only then are they averaged:

- *Fixed:* 0.8 × MF + 0.2 × content for films with ratings, content alone for new films.
- *Adaptive:* the same, but a user with few ratings is ranked more by the bias baseline and less
  by MF. The film's rating count also sets how much content is trusted; tuning chose a plain
  switch at the first rating over a gradual change.
- *Fallbacks:* popularity replaces content for a user with no liked film; the bias baseline serves
  a user with no history.

On T0 the fixed hybrid is about level with MF (+0.007 ± 0.003 NDCG@5): there are no new films, so
content adds little. On T1 it doubles MF's score because it can recommend new films. Adapting to
the user's history helped on the tuning window (+0.008 ± 0.002) but **not** on validation
(-0.010 ± 0.005 on T0), so the simpler fixed hybrid is the better choice there.

**Two-Tower:** one network turns the films a user rated into a vector, another turns a film's
embedding and content features into a vector, and their dot product is the score. It is trained to
pick the liked film out of all the films available at that moment. It is the best single model in
the rolling evaluation below, but the hybrid is still better. A deeper version (MLP, dropout) did
not help. For a user with only three picks it is weaker than the hybrid (0.471 against 0.522).

**Gated hybrid (rejected experiment):** mixing the Two-Tower into the fixed hybrid, with a weight
that depends on the film's popularity, raised NDCG@5 from 0.576 to 0.597 on a later window inside
the training data. It failed two of the four rules set in advance: it was not reliably better than a
constant weight, and it hurt simulated users with three picks (0.641 against 0.692). The experiment
stopped there, without a validation run, and the fixed hybrid stays the default. Details:
[docs/RESULTS.md](docs/RESULTS.md#gated-hybrid-rejected).

**Star ratings (not in the model):** real stars make the lists more personal at the same accuracy, and
more accurate only with many ratings. The served model still uses favorites only. Details in
[docs/RATINGS.md](docs/RATINGS.md). Using them only from 10 or 20 ratings on, or blending them in
gradually, did not pass either: [docs/RATING_SWITCH.md](docs/RATING_SWITCH.md).

**Rolling evaluation (closest to real use).** Models are refit every month on everything rated so
far, and a new film can be recommended from its release day. A request is one user on one day they
rated something: 2,737 requests, July 2021 to June 2022.

| Model (validation) | NDCG@5 | Recall@5, new films | Recall@5, films with 500+ ratings |
|---|---|---|---|
| Popularity (count of ratings ≥ 4) | 0.189 | 0 | 0.337 |
| Content-based | 0.325 | 0.582 | 0.361 |
| Item-based CF | 0.397 | 0 | 0.497 |
| Bias baseline | 0.430 | 0 | 0.526 |
| MF, PyTorch, MSE | 0.446 | 0 | 0.540 |
| MF, NumPy, ALS | 0.448 | 0 | 0.544 |
| MF, NumPy, SGD | 0.449 | 0 | 0.543 |
| MF, PyTorch, BPR | 0.473 | 0 | 0.537 |
| **Hybrid, fixed weights** | **0.546** | 0.995 | 0.528 |
| Hybrid, adaptive weights | 0.541 | **0.997** | 0.529 |
| Two-Tower | 0.506 | 0.527 | **0.563** |

The fixed hybrid beats its MF part by +0.098 ± 0.008, and all of that comes from new films: on the
14% of requests where the user liked a film with no ratings yet it gains 0.84, on the rest it loses
0.02, because the new film takes a place in the list. The gain here is from *showing the new
release*, not from content: with monthly refits there is almost never more than one new film to
choose from, and giving every new film the same score works equally well (-0.001 ± 0.001).
Content earns its place only when several new films compete, as on T1.

What each part contributes on T1 (NDCG@5 change when it is removed from the adaptive hybrid):
content on new films -0.178, calibration -0.127 (min-max scaling instead), the separate
calibration for new releases -0.062, MF -0.007 (bias instead; -0.017 on T0).

```bash
uv run python scripts/evaluate.py   # prints the T0 and T1 tables on validation
```

Full tables, ablations and limitations: [docs/RESULTS.md](docs/RESULTS.md). Protocol and model
definitions: [docs/METHODOLOGY.md](docs/METHODOLOGY.md). Code map:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Project structure

```
configs/            experiment configs (YAML): model, hyperparameters, K, α
data/               raw + processed data (not in git)
docs/               results, methodology, architecture, serving, API, container
resources/marvel/   curated: film and series lists, characters, style scores, release dates
notebooks/          EDA only
src/recsys/
  data/             loading, Marvel filtering, split
  features/         content / style vectors
  models/           popularity, bias, content, item_knn, mf, torch_mf, two_tower, calibration, hybrid,
                    gated_hybrid
  evaluation/       metrics, one evaluator for all models, rolling evaluation, hybrid tuning
  serving/          model file, inference and page layout, NumPy only
  api/              FastAPI server
  export.py         fitted models -> model file
  pipeline.py       shared setup: data, models, rolling steps
  compute.py        runs heavy jobs one at a time within CPU, memory and time limits
frontend/           React + Vite, mobile-first
scripts/            evaluate.py, evaluate_rolling.py, run_experiments.py, tune_*.py, evaluate_picks.py, export_model.py,
                    check_serving_parity.py, benchmark_serving.py, benchmark_api.py,
                    benchmark_container.py, data builders
reports/            reported numbers of the experiments (reference) and figures
tests/              pytest
```

## Reproducing the results

After building the data (see [Data](#data)), each command reads its settings and seeds from
`configs/` and writes to `data/reports/`. None of them scores the test set: that was
done once ([final results](docs/FINAL_RESULTS.md)).

| Result | Command | Settings | Runs |
|---|---|---|---|
| MF search (SGD and ALS, 3 seeds) | `uv run python scripts/run_experiments.py mf_search` | `configs/experiments/mf_search.yaml` | 24 fits |
| PyTorch MSE and BPR | `uv run python scripts/run_experiments.py torch_mf` | `configs/experiments/torch_mf.yaml` | 11 fits |
| SGD learning rate (training loss only) | `uv run python scripts/run_experiments.py mf_learning_rate` | `configs/experiments/mf_learning_rate.yaml` | 3 fits |
| Hybrid calibration and weights | `uv run python scripts/tune_hybrid.py` | `configs/experiments/hybrid_tuning.yaml` | 12 monthly fits |
| T0 and T1 tables | `uv run python scripts/evaluate.py` | `configs/evaluation.yaml` | every model once |
| Hybrid ablation on T0 and T1 | `uv run python scripts/evaluate.py --ablation` | `configs/hybrid.yaml` | 1 fit |
| Rolling table, ablation, calibration | `uv run python scripts/evaluate_rolling.py` | `configs/rolling.yaml` | 12 monthly fits per model |
| Two-Tower steps, tuning window (after the hybrid row) | `uv run python scripts/tune_two_tower.py` | `configs/experiments/two_tower_tuning.yaml` | 10 variants, 12 monthly fits each |
| Two-Tower steps, validation | `uv run python scripts/run_experiments.py two_tower` | `configs/experiments/two_tower.yaml` | 15 fits |
| Gated hybrid (after the hybrid row) | `uv run python scripts/evaluate_gate.py`, then `plot_gate.py` | `configs/experiments/gated_hybrid.yaml` | 25 fits of the Two-Tower, 13 of the hybrid |
| Star ratings | `uv run python scripts/evaluate_ratings.py`, then `plot_ratings.py` | `configs/experiments/explicit_ratings.yaml` | 5 ALS fits, about 9 minutes |
| Rating switch | `uv run python scripts/evaluate_switch.py`, then `plot_switch.py` | `configs/experiments/rating_switch.yaml` | 5 ALS fits, about 3 minutes |
| Users with 1, 3 or 5 picks | `uv run python scripts/evaluate_picks.py` | in the script | 7 models once |
| Model file for serving | `uv run python scripts/export_model.py` (parity also needs `--cutoff 2021-07-01`) | `configs/hybrid.yaml`, `configs/mf.yaml` | 1 fit each |
| Personalization analysis (after serving parity) | `uv run python scripts/evaluate_personalization.py`, then `plot_personalization.py` | `configs/experiments/personalization.yaml` | none |
| Error analysis (after `final_evaluation.py --rehearsal`) | `uv run python scripts/analyze_errors.py`, then `plot_errors.py` | none | none |
| API speed and page checks (needs the model file) | `uv run python scripts/benchmark_api.py` | in the script | none |
| Container checks, size and speed | `docker compose build`, then `uv run python scripts/benchmark_container.py` | `Dockerfile` | none |
| Serving parity, speed and size | `uv run python scripts/check_serving_parity.py`, then `benchmark_serving.py` | in the scripts | 2 fits |

`run_experiments.py` saves every run's training history, draws the training curves and prints
the difference from the reported numbers (`reports/reference/`). `--only k32_l0.1` runs a
subset, `--check` only compares.

Heavy scripts run one job at a time on at most 2 cores, at low priority, with a time limit per
job, and refuse to start while another one is running (`src/recsys/compute.py`). Finished jobs
are saved, so rerunning the same command continues where it stopped (`evaluate.py` needs
`--resume` for that). Curves of the reported search: `reports/figures/mf_training_curves.png`.

## Setup

For the server and its container, follow [docs/SETUP.md](docs/SETUP.md): it goes from a clean clone to a
running API, with the downloads, the TMDB key and what each license allows.

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you).

```bash
uv sync                      # creates .venv with all dependencies
git config core.hooksPath .githooks   # enable repo git hooks
uv run pytest                # tests
uv run ruff check .          # lint
uv run jupyter lab           # notebooks
```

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

## Data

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

With `--without-tmdb` the second command needs no key and no artwork ([docs/SETUP.md](docs/SETUP.md#without-tmdb)).
This product uses the TMDB API but is not endorsed or certified by TMDB.

EDA (`notebooks/01_eda.ipynb`, activity rules applied over the whole timeline): the data is dense
(20% of user-film pairs are rated), the top 10 films hold 35% of ratings, 47% of ratings are ≥ 4, and nearly all ratings were given
from 2015 on.

> F. Maxwell Harper and Joseph A. Konstan. 2015. The MovieLens Datasets: History and Context.
> ACM Transactions on Interactive Intelligent Systems 5, 4, Article 19.

## Disclaimer

Fan/portfolio project for research and learning, not affiliated with or endorsed by Marvel,
Disney, GroupLens, IMDb or TMDB. The repository contains no ratings data and no artwork.
