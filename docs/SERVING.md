# Serving

How the fixed hybrid leaves the training code and answers a visitor who picked a few titles.
This page covers the model file and the inference module. The web API is
in [API.md](API.md).

All quality numbers are **validation** results. The test set was not used: the export refuses a
training cutoff later than 2022-07-01, the day the test set starts.

## Overview

```mermaid
flowchart LR
  train["scripts/export_model.py: ALS fit"] --> artifact["artifact: manifest.json + arrays.npz"]
  artifact --> scorer["serving/scorer: HybridScorer.recommend(picks)"]
  train -. fitted offline models .-> parity["scripts/check_serving_parity.py"]
  artifact --> parity
```

| File | Role |
|---|---|
| `src/recsys/serving/artifact.py` | Format of the model file: save, load, check. |
| `src/recsys/serving/scorer.py` | Picks in, ranked titles out. |
| `src/recsys/export.py` | Turns fitted models into an artifact. The only file that knows both sides. |

`recsys.serving` imports NumPy and nothing else: no FastAPI, PyTorch, pandas, or training code. A
test checks this in a fresh process, and it also ran in an environment with only NumPy installed.

## The artifact

`artifacts/hybrid-<cutoff>/` (not in git) holds the arrays and a readable manifest:

| Manifest part | Content |
|---|---|
| `schema_version`, `model_version` | Layout of the files; training cutoff plus a hash of the numbers and settings, so the same model always has the same version. |
| `training` | Cutoff (exclusive), last rating, number of ratings, users and films, activity rules, ALS convergence. |
| `model`, `calibration` | Weights, regularization, seed, global mean, and the Platt curves. |
| `dataset` | Source, citation and terms of MovieLens 32M; SHA-256 of the training ratings, catalog and curated files. |
| `feature_schema` | Name of each of the 142 content features, block weights, scaling. |
| `titles` | The 118 titles in row order. |

It holds no user ids, ratings or user vectors. Loading fails on another schema version, a checksum
mismatch, a manifest edited after export, wrong shapes, or non-finite numbers.

The production model uses 527,853 ratings from 37,118 users before 2022-07-01. 67 films have a
score from ratings. The other 51 titles do not: 36 series and 15 newer films.

## Fold-in: a taste vector without training

A visitor was not in the training data. The film vectors $q_i$ stay fixed, and the visitor's vector
$p$ and bias $b$ solve one small ridge regression over the $n$ rated picks:

$$\Big(\sum_i z_i z_i^\top + n\Lambda\Big)\begin{bmatrix}p\\b\end{bmatrix} = \sum_i (r_i-\mu-b_i)\,z_i, \qquad z_i=\begin{bmatrix}q_i\\1\end{bmatrix}$$

This is the equation ALS solves for every training user, with 33 unknowns. A pick counts as a 5-star
rating, as in the onboarding simulation.

## Cold start

| Selection | Main list (67 films with ratings) | Shelf of titles without ratings |
|---|---|---|
| Nothing | Bias baseline: best rated first, same for everyone | Empty: nothing to be similar to |
| Rated films only | 0.8 MF (fold-in) + 0.2 content | By content similarity |
| Series or unrated films only | 0.8 bias + 0.2 content | By content similarity |
| Both kinds | 0.8 MF from the rated picks + 0.2 content from all picks | By content similarity |

**Why the fallback keeps the bias baseline.** With only unrated picks there is no taste vector, so
content is the only personal signal. Ranking by content alone would be much worse. Hiding the
picks from the collaborative part simulates this case:

| Validation NDCG@5, 584 users | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| Content alone | 0.299 | 0.295 | 0.325 |
| Bias baseline alone (ignores the picks) | 0.515 | 0.515 | 0.515 |
| **Bias + content (served)** | 0.520 | 0.521 | 0.526 |

This is a proxy: the hidden picks are films. MovieLens has no series, so recommendations from series
picks cannot be measured.

The shelf leaves out titles that share no character with the picks, so it can be short or empty
(Moon Knight alone gives an empty shelf).

## Parity with the offline evaluation

`scripts/check_serving_parity.py` compares the artifact, loaded from disk, with the offline
`HybridRecommender`, on 2,000 random users for each of two cutoffs (2021-07-01 and 2022-07-01).

**Same inputs, same frozen parameters:**

| Check | Largest difference | Same top 10 |
|---|---|---|
| Score, with the offline user vector | 2.4e-15 | 100% |
| Score, visitor without history | 0 | 100% |
| Fold-in against one offline ALS user step | 5.9e-15 | - |
| Order of the unrated MovieLens films | - | 100% |
| Score, fold-in against the vector stored by training | 0.0033 | 97-98% |

The first four are floating-point noise. The last one is a real, small difference. ALS updates the
users and then the films, so the stored user vectors match the film vectors of half a step earlier.
Fold-in uses the final film vectors.

**Fold-in against retraining.** The offline simulation retrains the model with the picks as extra
users. The server cannot, so the parameters differ by design:

| Validation NDCG@5, 584 users | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| Retrained with the picks | 0.521 | 0.522 | 0.527 |
| Fold-in (served) | 0.521 | 0.523 | 0.529 |
| Difference ± standard error | +0.0003 ± 0.0011 | +0.0013 ± 0.0013 | +0.0020 ± 0.0017 |
| Shared titles in the top 5 (rated films) | 99% | 98% | 98% |

No measurable loss from skipping the retraining.

## How personal is the list?

Not very, with a few picks. The served top 5 shares 78-79% of its titles with the list everyone gets
without picking anything: about one title in five changes. The gain over that list is
+0.006 ± 0.006 (1 pick), +0.008 ± 0.006 (3) and +0.014 ± 0.006 (5) NDCG@5. Only the last is more than
two standard errors from zero. The app should not promise more, and its visible personalization will
come mostly from the shelf and the explanations. [PERSONALIZATION.md](PERSONALIZATION.md) looks at the
causes.

## Speed and size

`scripts/benchmark_serving.py`, one thread on an Apple silicon laptop, 5,000 requests per row.
Inference only, without a web server. A small cloud machine will be slower.

| Selection | P50 | P95 |
|---|---|---|
| Nothing | 0.015 ms | 0.016 ms |
| 5 rated | 0.084 ms | 0.089 ms |
| 5 unrated | 0.059 ms | 0.062 ms |
| 3 rated + 2 unrated | 0.084 ms | 0.088 ms |
| 20 rated | 0.088 ms | 0.092 ms |

| Measure | Value |
|---|---|
| Artifact on disk | 175 KB (arrays 150, manifest 24) |
| Loading the model (median / max of 20 fresh processes) | 9.5 / 10.6 ms |
| Importing NumPy, before that | 99 ms |
| Memory: Python / with NumPy / with the model | 16 / 33 / 35 MB |
| Memory after the benchmark's requests | 52 MB, does not grow with more requests |

## Differences from the original plan

| Plan | Built | Why |
|---|---|---|
| Item-based CF plus content, with a high content weight | Fixed hybrid: MF fold-in 0.8, content 0.2 | With 3 picks content alone scores 0.295 and the hybrid 0.522. |
| One list with every title | Titles without ratings on their own shelf | Offline, a film without ratings gets a "just released" bonus. It put one in the top 5 of 96-98% of the users checked. That is wrong for a series or a film from years ago, and was never measured on series. |
| Endpoint for known MovieLens users | None | The app does not need it, and it would mean shipping user vectors. |
| Popularity for unknown users | Bias baseline | Better on validation: 0.515 against 0.391 for the same users. |
| Two-Tower if it wins | Not served | It lost to the hybrid, most clearly with few picks. |

"Not for me" only hides a title. Using it as a low rating was never measured.

## Reproduce

```bash
uv run python scripts/export_model.py                       # production artifact, 3 minutes
uv run python scripts/export_model.py --cutoff 2021-07-01   # validation cutoff, for parity
uv run python scripts/check_serving_parity.py               # 5 minutes, then seconds
uv run python scripts/benchmark_serving.py                  # 5 seconds
```

The numbers of this page are in `reports/reference/serving.json`.
