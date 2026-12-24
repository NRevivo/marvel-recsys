# Do star ratings improve the recommendations?

The app stores half-star ratings, but the served hybrid uses favorites only. This experiment asks
whether the ratings should also reach the model.

**The test set was not used.** The served model and its scoring are unchanged: the arms only change what
goes into it. The rules were written before the first run in `configs/experiments/explicit_ratings.yaml`.
All numbers are in `reports/reference/explicit_ratings.json`.

## Short answer

1. **Ratings make the lists clearly more personal at the same accuracy.** Mean over 3, 5 and 10
   ratings, confirmation years: distance between two visitors 0.457 → 0.607, the same first title for
   90% → 66%, NDCG@5 +0.002 [-0.002, +0.006].
2. **They are not more accurate until there are many of them.** With 20 ratings NDCG@5 rises by 0.011
   to 0.020 in all five years (in the first one the interval still includes 0). With 3 or 5 it does not rise reliably, and in one year it fell.
3. **No arm met the accuracy criterion.** Only ratings + favorites met the "same accuracy, more
   personal" criterion on both confirmation and validation, and it is nearly identical to ratings alone.
4. **Recommendation: do not feed ratings to the model yet.** See [Recommendation](#recommendation).

## Method

A simulated visitor is a real user with ratings before a window and at least one liked film (4 stars or
more) in it. The film vectors are trained once per window without any of its visitors. Each visitor
reveals 1, 3, 5, 10 or 20 of their real earlier ratings, drawn at random (5 draws, averaged). Every arm
gets the same titles and hides the same ones, and the tables use the same visitors at every length: those
with at least 20 earlier ratings.

| Arm | Collaborative part | Content part |
|---|---|---|
| Best rated for everyone | none (reference) | none |
| Favorites only (served, baseline) | liked titles count as 5 stars | liked titles |
| Liked titles, real stars | liked titles with their stars | liked titles |
| Star ratings | every title with its stars | liked titles |
| Positive / negative | liked = 4+, disliked = 2.5 or less, the middle dropped | liked − 0.5 · disliked |
| Ratings + favorites | as star ratings, a favorite counts twice | a favorite counts twice |
| Shuffled ratings (control) | the visitor's own stars, on the wrong titles | by the shuffled stars |

| Window | Role | Visitors |
|---|---|---|
| 2017-07 to 2018-06 | choose the two constants (0.5 and 2 above) | 508 |
| 2018-07 to 2019-06 | check; the served calibration was fitted here | 722 |
| 2019-07 to 2021-06 | confirmation, two years | 735 + 450 |
| 2021-07 to 2022-06 | validation, one run, only after passing confirmation | 389 |

Intervals are 95%, from 10,000 paired resamples of whole users. The three main p-values are
Holm-adjusted.

## Results

Mean over 3, 5 and 10 ratings.

**Confirmation**

| Arm | NDCG@5 | Recall@5 | Personalization | Coverage | Diversity | Disliked | Same first title |
|---|---|---|---|---|---|---|---|
| Best rated for everyone | 0.656 | 0.753 | 0.271 | 16% | 0.826 | 3.5% | 94% |
| Favorites only (served) | 0.657 | 0.752 | 0.457 | 32% | 0.823 | 3.3% | 90% |
| Liked titles, real stars | 0.658 | 0.752 | 0.474 | 43% | 0.827 | 3.4% | 84% |
| Star ratings | 0.659 | 0.752 | 0.607 | 65% | 0.828 | 3.2% | 66% |
| Positive / negative | 0.653 | 0.748 | 0.547 | 62% | 0.825 | 3.3% | 77% |
| Ratings + favorites | 0.659 | 0.753 | 0.609 | 66% | 0.826 | 3.2% | 65% |
| Shuffled ratings (control) | 0.601 | 0.702 | 0.706 | 83% | 0.834 | 5.0% | 57% |

**Validation**

| Arm | NDCG@5 | Recall@5 | Personalization | Coverage | Diversity | Disliked | Same first title |
|---|---|---|---|---|---|---|---|
| Best rated for everyone | 0.564 | 0.689 | 0.313 | 16% | 0.808 | 3.2% | 90% |
| Favorites only (served) | 0.574 | 0.695 | 0.491 | 33% | 0.819 | 2.8% | 86% |
| Liked titles, real stars | 0.572 | 0.691 | 0.512 | 40% | 0.829 | 3.0% | 80% |
| Star ratings | 0.580 | 0.698 | 0.631 | 57% | 0.833 | 2.4% | 63% |
| Positive / negative | 0.573 | 0.692 | 0.569 | 55% | 0.828 | 2.5% | 77% |
| Ratings + favorites | 0.582 | 0.700 | 0.631 | 57% | 0.831 | 2.5% | 62% |
| Shuffled ratings (control) | 0.523 | 0.637 | 0.721 | 80% | 0.833 | 4.6% | 55% |

Personalization: Jaccard distance between two visitors' lists. Coverage: films that appear in any list.
Disliked: of the recommended films the visitor really rated, the share they gave 2.5 or less. The first
title is *Spider-Man: Into the Spider-Verse* for every arm.

![Every measure by number of ratings](../reports/figures/ratings_by_length.png)

### Against favorites only

NDCG@5 difference, mean over 3, 5 and 10 ratings.

| Arm | Check year | Confirmation (Holm p) | Validation |
|---|---|---|---|
| Star ratings | -0.009 [-0.016, -0.002] | +0.002 [-0.002, +0.006] (0.78) | +0.006 [-0.003, +0.015] |
| Positive / negative | -0.009 [-0.014, -0.003] | -0.004 [-0.008, -0.001] (0.03) | -0.001 [-0.007, +0.005] |
| Ratings + favorites | -0.009 [-0.016, -0.002] | +0.002 [-0.003, +0.006] (0.78) | +0.008 [-0.001, +0.017] |

### By number of ratings

NDCG@5, star ratings minus favorites only.

| Ratings | Confirmation | Validation |
|---|---|---|
| 1 | +0.001 [-0.002, +0.003] | -0.000 [-0.006, +0.005] |
| 3 | -0.001 [-0.006, +0.003] | -0.005 [-0.013, +0.002] |
| 5 | -0.001 [-0.006, +0.004] | +0.008 [-0.002, +0.018] |
| 10 | +0.008 [+0.002, +0.014] | +0.016 [+0.004, +0.028] |
| 20 | +0.020 [+0.012, +0.027] | +0.019 [+0.006, +0.033] |

![Difference in every year](../reports/figures/ratings_by_year.png)

On everybody who has enough ratings, not only the heavier users, 3 and 5 ratings are slightly *worse*
than favorites in the confirmation years: -0.006 [-0.009, -0.002] and -0.008 [-0.013, -0.003].

### The criteria

| | Star ratings | Positive / negative | Ratings + favorites |
|---|---|---|---|
| More accurate: +0.01 and significant | no | no | no |
| Same accuracy and more personal, confirmation | yes | no | yes |
| The same, validation | no: -0.0053 at 3 ratings, limit -0.005 | no | yes |

## What it means

- **The numbers carry real information.** Shuffling a visitor's stars costs 0.058 NDCG@5 and raises the
  disliked share from 3.2% to 5.0%.
- **Personalization alone proves nothing.** The shuffled control has the *most* varied lists.
- **The gain comes from the lower ratings, not from finer liking.** Real stars on liked titles only
  change little. Adding the titles rated below 4 is what separates visitors.
- **Dropping the numbers loses it.** Positive / negative is no better than favorites on
  validation and significantly worse on confirmation.
- **Fewer popular lists, not no popularity.** The top 5 shares 70% of its titles with the best rated
  list, down from 83%.

![Accuracy against personalization](../reports/figures/ratings_trade_off.png)

## Recommendation

Keep the served model as it is, and keep collecting ratings. Reasons:

- The planned accuracy gain was not found, and a new visitor has few ratings: exactly where ratings do
  not help and may hurt.
- The check year disagrees with the others. The design said it "must agree", but the config did not turn
  that into a criterion. Under the stricter reading, no arm passes.
- Ratings + favorites passed where ratings alone failed by 0.0003. The two are practically the same
  model, so this is not evidence that favorites add something.

**A hypothesis, not a result:** use the stars only from 10 or 20 ratings on, and favorites before that.
It was read off these results, so these windows cannot confirm it. The years before 2017-07 have not
been used by this experiment and could. Tested since, and it did not hold: [RATING_SWITCH.md](RATING_SWITCH.md).

## Limitations

- MovieLens has no favorites. They are stand-ins made from the rating (4.5 or more), so "ratings +
  favorites" tests a formula, not whether a heart says more than stars.
- The titles are a random sample of what a user rated. App visitors choose what to rate.
- The tables use users with at least 20 Marvel ratings, who are heavier users than most visitors.
- 124 of the 389 validation users are also in the confirmation years, so the two are not independent.
- Series have no ratings in MovieLens and are not covered.
- The yearly breakdown was added after the results were seen. It is descriptive and chose nothing.

Reproduce: `uv run python scripts/evaluate_ratings.py` (about 9 minutes, one core), then
`uv run python scripts/plot_ratings.py`.
