# The final evaluation: protocol

*The test has since been run, once: see [FINAL_RESULTS.md](FINAL_RESULTS.md). The text below is as it was before.*

**Written before the test set was scored.** Everything so far was chosen on validation, where more than
110 settings were tried, so the validation scores are optimistic. The test set (July 2022 to October 2023)
gives one number that no choice has seen. It is scored once.

The machine-readable version is [protocol.yaml](../configs/final/protocol.yaml). The script reads it, so what is
written there is what happens.

## What is frozen

| Frozen | How |
|---|---|
| Settings of all 12 models, hybrid weight and calibration | `configs/*.yaml` |
| Model, metric and protocol code, package versions | `src/recsys/...`, `uv.lock` |
| Ratings, catalog, character roles, release dates | the files themselves |

[frozen.json](../configs/final/frozen.json) holds the SHA-256 of each of the 42 files. After any change the
script stops.

The settings are frozen; the learned numbers (factors, biases) are fitted again on all ratings before
2022-07-01. That history is 527,853 ratings of 37,118 users, the same as in the training record of the model the
app serves, and the script checks these two counts. The hybrid's calibration is **not** fitted again: it comes from
2018-2019 and stays.

## The question

> Does the fixed hybrid, the model the app serves, keep its advantage on a period that no decision has seen?

Two situations, as on validation ([METHODOLOGY.md](METHODOLOGY.md#3-evaluation)):

- **T0, primary.** Only films released before 2022-07-01: 67 films. All of them have ratings in the history.
- **T1, secondary situation.** Also films released during the window: 72 films, 5 of them new.

A user counts if they have at least 5 ratings in the history and gave at least one candidate film 4 stars or
more in the window.

## Metrics

- **Primary: NDCG@5**, averaged over users. It rewards liked films in the first five places, more so near the top.
- **Secondary, reported without a test:** NDCG@10, Precision@5 and @10, Recall@5 and @10, coverage@5, recall@5 on new films (T1),
  RMSE and MAE for the models that predict ratings, and NDCG@5 by history size (T0).

## Comparisons and success criteria

Four comparisons, hybrid minus baseline, on the same users:

| | Situation | Baseline | Criterion | Why |
|---|---|---|---|---|
| 1 | T0 | Popularity (ratings ≥ 4) | better | Is it more than a bestseller list? |
| 2 | T0 | Bias baseline | better | Is there personal taste beyond "good films"? |
| 3 | T0 | MF (ALS) | not worse by 0.01 or more | Did adding content cost quality on known films? |
| 4 | T1 | Content-based | better | Does it beat the strongest simple way to rank new films? |

Comparison 3 does not ask for "better" on purpose. On validation the hybrid was ahead of MF by only 0.0065 on
T0; its advantage is with new films. A gain that small may well not show on the test, and asking for it
would invite reading noise. MF is not the baseline on T1, because it cannot rank a film without ratings: winning
there would prove nothing.

| Result | Conclusion |
|---|---|
| All four pass | **Confirmed** |
| 1 and 2 pass, 3 or 4 fails | **Partly confirmed**: personal ranking works, and the failed part is named |
| 1 or 2 fails | **Not confirmed** |

The other models are reported with the same metrics and an interval for "hybrid minus model", as description. If one of
them scores higher than the hybrid, the report says so.

## Statistics

- **Unit:** the user. Each user has one list per situation, so there is one difference per user.
- **Test:** paired sign-flip permutation test, one-sided, 10,000 permutations. If two models were equally good, swapping
  them for a user would only change the sign of that user's difference. The p-value is how often random signs
  give a mean as high as the real one. For comparison 3 the margin 0.01 is added to the differences first.
- **Four comparisons at once:** Holm's correction, with a total error of 0.025 one-sided (the usual 0.05 two-sided).
- **Interval:** 95% bootstrap over users, 10,000 resamples. It is not corrected for four comparisons, so the decision comes
  from the adjusted p-value and the interval shows the size of the effect.
- **Seed:** 42 everywhere. Models trained with random starts are run with this one seed, as on validation.

## Rules

1. One run: `scripts/final_evaluation.py --run-test-once`. It is the only code that scores the test set. It refuses to
   run when a frozen file changed, when something is not committed, when the rehearsal did not pass on these files,
   or when a result exists.
2. No score is shown before all models are finished. After a crash without a result, the run continues with the same files.
3. The result is published whatever it is, next to the validation result.
4. No setting changes afterwards, and the app keeps its model. A later idea needs new data.
5. The lists of every user are saved locally, so error analysis needs no second run. Anything found that way is
   a hypothesis, not a result.

## What the test cannot show

- **New films.** Only five films are new in the T1 window. The statistics treat users as the sample, not films, so
  comparison 4 is about these five films. T1 also ranks films before their release
  ([why it flatters](RESULTS.md#t1-films-released-before-the-window-ends-validation-1357-users-67-films)).
- **The app's visitors.** The test measures people with a rating history on MovieLens, not somebody who picks three films,
  and it measures the model's ranking, not the way the app arranges it in shelves.
- **Series.** They have no ratings.
- **Rolling evaluation** is not repeated on the test. It would train on test ratings month by month, and the
  served model is not trained that way.

What was already known about the test period: its number of ratings, and the first data exploration, which
counted ratings over the whole timeline. The minimum of 50 ratings per film was set after it, and it removed no film.
The character roles were written by hand in 2026, when all these films were already out. No model score has
ever been computed on the test period.

## Rehearsal on validation

`--rehearsal` runs exactly the code of the test one year earlier: history before 2021-07-01, window until 2022-07-01.
Ratings from the test period are not even read from the file. All numbers here are **validation results**
([final_rehearsal.json](../reports/reference/final_rehearsal.json)).

All 12 models gave the NDCG@5 already reported in [RESULTS.md](RESULTS.md), on T0 and T1, to four decimals.

| | Hybrid minus | Difference (validation) | 95% interval | Adjusted p | |
|---|---|---|---|---|---|
| 1 | Popularity, T0 | +0.1716 | 0.1436 to 0.1998 | 0.0004 | passes |
| 2 | Bias baseline, T0 | +0.0362 | 0.0221 to 0.0506 | 0.0004 | passes |
| 3 | MF (ALS), T0, margin 0.01 | +0.0065 | 0.0001 to 0.0130 | 0.0004 | passes |
| 4 | Content-based, T1 | +0.1902 | 0.1699 to 0.2101 | 0.0004 | passes |

This shows that the procedure works. It is not evidence for the hybrid, because the hybrid was chosen on this data.
With 10,000 random permutations the smallest possible p-value is 1 / 10,001; Holm multiplies it by four, which gives 0.0004.

**The rehearsal found a mistake.** In the first run the four models trained with SGD differed from the reported scores
by up to 0.006, while all the others were identical. The history had the same rows in another order, and SGD shuffles
rows by position. The order is now that of the data file, a test checks it, the files were frozen again and
the rehearsal was repeated. It also gives a scale: differences of about 0.006 between these models can come
from the order of the rows alone. The hybrid uses ALS and did not change.

## Reproduce

```bash
uv run python scripts/final_evaluation.py --freeze      # before the test only
uv run python scripts/final_evaluation.py --rehearsal   # 10 minutes, at most 2 cores
```

`--freeze` compares files byte by byte, so data built again on another machine needs its own freeze.
