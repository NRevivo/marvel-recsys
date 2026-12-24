# Marvel Picks | Hybrid Recommendation System

[![CI](https://github.com/NRevivo/marvel-recsys/actions/workflows/ci.yml/badge.svg)](https://github.com/NRevivo/marvel-recsys/actions/workflows/ci.yml)

An end-to-end recommendation system that combines collaborative filtering and content-based features to deliver
personalized Marvel movie recommendations.

Built on 696K+ MovieLens ratings, the project compares 12 recommendation models, from popularity baselines to neural
Two-Tower architectures, using temporal evaluation and statistical significance testing.

**[Live demo](https://marvel.noamrevivo.info)**

[![The app: a first recommendation and a shelf chosen from three favorites](https://marvel.noamrevivo.info/screenshots/for-you.jpg)](https://marvel.noamrevivo.info)

**Stack:** Python · NumPy · PyTorch · SciPy · pandas · DuckDB · FastAPI · Docker · React · TypeScript · Tailwind CSS

**Held-out test, July 2022 to October 2023**

- The chosen model, a hybrid of matrix factorization and film content, has the highest NDCG@5 of the 12 models.
- **+7.4% NDCG@5 over the bias baseline**, the hardest simple method to beat (0.560 against 0.522, 1,023 users).
- All four hypotheses written down before the test passed.

These are offline results on past MovieLens users. They do not measure the live app.

[Final results](docs/FINAL_RESULTS.md) · [Error analysis](docs/ERROR_ANALYSIS.md) · [Methodology](docs/METHODOLOGY.md) · [All documentation](docs/README.md)

## Results

NDCG@5 rewards liked films near the top of a five-film list. T0, the main scenario, has only films that were
already out. T1 adds the five released during the test period.

| Model | T0 | T1 |
|---|---|---|
| **Hybrid, fixed weights (chosen)** | **0.560** | **0.446** |
| Hybrid, adaptive weights | 0.554 | 0.437 |
| Matrix factorization, NumPy, ALS | 0.554 | 0.360 |
| Matrix factorization, PyTorch, MSE | 0.551 | 0.358 |
| Two-Tower, PyTorch | 0.546 | 0.375 |
| Matrix factorization, NumPy, SGD | 0.545 | 0.354 |
| Matrix factorization, PyTorch, BPR | 0.530 | 0.344 |
| Bias baseline (user and film averages) | 0.522 | 0.338 |
| Item-based collaborative filtering | 0.464 | 0.300 |
| Content-based | 0.316 | 0.334 |
| Popularity, ratings of 4 or more | 0.291 | 0.191 |
| Popularity, all ratings | 0.226 | 0.150 |

![The four predefined comparisons, on validation and test](reports/figures/final_comparisons.png)

The hybrid is better than popularity and the bias baseline on T0, and than content on T1. Against ALS the
hypothesis was only **non-inferiority**: adding content does not cost quality on known films. The gain there is small
(+0.0065) and no superiority is claimed. The lead over the adaptive hybrid and the Two-Tower on T0 is within the
uncertainty. On T0 the differences to the bias baseline and ALS are about the same as on
validation; on T1 the lead over content fell from 55% to 33%.

## Decisions that shaped it

**Split by time, not by user.** With a split per user, a model can learn from ratings given after another
user's test ratings. Here one date separates past from future for everybody, and a film can only be recommended if it
was already released.

**A baseline that is hard to beat.** Popularity rewards old films that had decades to collect ratings. A bias model,
the average plus a user and a film correction, scores much higher. Every gain is judged against it.

**Check the optimizer, not only the score.** The first SGD version stopped on a flat stretch, before it had learned any
taste. After the fix, ALS solves the same objective by another route as a check: the losses are within 0.6% and both
rank the same.

**Calibrate before mixing.** Collaborative and content scores mean different things. Each becomes a probability of
liking the film before they are averaged. With plain min-max scaling instead, the adaptive hybrid loses 0.127 NDCG@5
on T1 (validation).

**Reject ideas by rules set in advance.** Mixing in the Two-Tower raised the average score but hurt users with three
picks. Star ratings made lists more personal but not more accurate for short histories. Both stayed out.

**Freeze, rehearse, then test.** Hypotheses, statistics and hashes of 42 files were committed before the test. A rehearsal on
validation found a row-order effect that moved the SGD models by up to 0.006.

More in [what each model taught](docs/MODELS.md) and the [protocol](docs/FINAL_EVALUATION.md).

## Limitations & Research Insights

![Films recommended more, or less, than they were liked, on validation](reports/figures/errors_films.png)

- **New releases.** Without ratings the model cannot tell a success from a failure. On T1 new films take 72% of the
  recommendations and get 28% of the likes. *Thor: Love and Thunder* went to 93% of the users; 8% liked it.
- **Personalization adds a modest amount.** The bias baseline, almost one list for everybody, reaches 93% of the hybrid's score.
- **Long histories.** From 20 ratings on, the Two-Tower scores higher than the hybrid. This was noticed after the test, so
  it is an observation, not a tested result.
- **Majority taste.** On validation, recommendations follow a film's average rating closely, and rarely rated films are
  found least often.

**Limits of the evidence:** 72 films and only five new ones; MovieLens users with at least five Marvel ratings, not visitors who pick
three favorites; and an unrated film counts as not liked. The app also differs from the test: it adds series, arranges
titles in shelves, and hides *Big Hero 6*, which the evaluation includes.

## From research to an app

![System architecture](docs/images/architecture.svg)

The server does not need PyTorch or the training code. It loads one versioned model file and computes a taste vector for a new
visitor from the picks, with NumPy, in about 0.1 ms on a laptop. Tests check its scoring formula against the research code.
The API is FastAPI in a read-only container; the app is React and TypeScript with types generated from the API.

The [live app](https://marvel.noamrevivo.info) runs the reported model version. After three favorites it opens a personal page; the whole catalog
can be browsed and filtered.

<p>
  <img src="https://marvel.noamrevivo.info/screenshots/picker-phone.jpg" height="380" alt="Choosing three favorites on a phone">
  <img src="https://marvel.noamrevivo.info/screenshots/for-you-phone.jpg" height="380" alt="The personal page on a phone">
  <img src="https://marvel.noamrevivo.info/screenshots/explore.jpg" height="380" alt="The catalog on a desktop">
</p>

## Run it

You need [uv](https://docs.astral.sh/uv/). The tests need no data, keys or trained model:

```bash
git clone https://github.com/NRevivo/marvel-recsys.git
cd marvel-recsys
uv sync
uv run pytest
```

Ratings, artwork and the trained model are not in git. [SETUP.md](docs/SETUP.md) builds them and starts the app;
[REPRODUCE.md](docs/REPRODUCE.md) has one command per reported result.

| Folder | |
|---|---|
| `src/recsys/` | Data, models, evaluation, serving, API |
| `frontend/` | React app |
| `configs/` | Every setting, and the frozen protocol |
| `reports/` | Reported numbers and figures |
| `docs/` | [Documentation](docs/README.md) |

## Data and license

Ratings: [MovieLens 32M](https://grouplens.org/datasets/movielens/) (Harper and Konstan, 2015,
[citation](docs/DATA.md#citation)). Information courtesy of IMDb (https://www.imdb.com). Used with permission.
This product uses the TMDB API but is not endorsed or certified by TMDB. A personal research project, not affiliated
with Marvel or Disney.

The [MIT license](LICENSE) covers the code only, not the data, the files in `resources/` or any film artwork.
