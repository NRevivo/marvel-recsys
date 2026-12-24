# When should star ratings reach the model?

[RATINGS.md](RATINGS.md) suggested using star ratings only once a visitor has 10 or 20 of them. That
was read off its own results, so it was a hypothesis. This experiment tests it on five years that the
first one did not score, and adds a gradual blend.

**No later data was read: ratings from 2017-07-01 on are dropped at loading, so neither validation nor
the test set was used.** The served model is unchanged. Rules: `configs/experiments/rating_switch.yaml`,
written before the first run. Numbers: `reports/reference/rating_switch.json`.

## Short answer

1. **The hypothesis did not hold.** Switching at 10 or at 20 ratings is not more accurate than favorites
   only: -0.005 [-0.011, +0.002] and -0.005 [-0.017, +0.006]. In 2016-17 the switch at 10 was clearly worse.
2. **The gradual blend is better than both switches, but the gain is small and not certain:** +0.003
   [-0.001, +0.008]. It is the only policy that no year speaks against.
3. **No policy passed.** The blend missed the personalization line by a hair: +0.0190, the rule says 0.02.
4. **Stars help the visitor who marked no favorite.** There they are compared with the same list for
   everyone, and from 10 ratings on they were better in every period of both experiments.
5. **Recommendation: keep favorites only.** See [Recommendation](#recommendation).

## Method

`score = (1 − w(n)) · favorites-only score + w(n) · star-ratings score`, both on the served hybrid's
probability scale. **n counts only ratings that collaborative filtering can use**: titles with a film
vector. Series and films without ratings in MovieLens do not count.

| Policy | w(n) |
|---|---|
| Favorites only (served, baseline) | 0 |
| Star ratings always | 1 |
| Switch at 10 / at 20 | 0 below the threshold, 1 from it on |
| Gradual blend | min(1, n / 20). The only function tried |

Visitors, random draws and measures are as in [RATINGS.md](RATINGS.md#method): real users, a model trained
without them, 1 to 20 of their real ratings revealed, everything else they rated hidden from the judged
list. Each policy is judged where it differs from the baseline: with 10, 15 and 20 ratings, and with 20
for the switch at 20. A visitor must have at least 10 unseen films left to rank.

**Window rules, checked by the code:** no window ends after 2017-07-01; a year counts only with 100
visitors or more; at least 3 years must count; none may be significantly worse; at least 60% must not be
negative.

## How many people reach the thresholds?

| Who | 10 usable ratings | 20 usable ratings |
|---|---|---|
| Simulated visitors, 2012-17 (2,882 visitor-years, 2,030 people) | 2,003 (70%) | 692 (24%) |
| … with at least 10 unseen films, so evaluated | 1,846 | 553 |
| All MovieLens users with a Marvel rating before 2022-07 (93,350) | 20.8% | 9.1% |

The first row is flattering: those users had at least 5 ratings and came back. In the app, 66 of the 117
titles have a film vector. Someone who rates titles at random needs about 18 ratings to have 10 usable
ones, and about 35 to have 20.

## Results

With 10, 15 and 20 ratings, 1,846 visitor-years. The switch at 20 is judged on 20 ratings only (553).

| Policy | NDCG@5 | Recall@5 | Personalization | Coverage | In common with best rated | Same first title | Disliked |
|---|---|---|---|---|---|---|---|
| Best rated for everyone | 0.720 | 0.859 | 0.634 | 46% | 100% | 50% | 4.0% |
| Favorites only (served) | 0.748 | 0.867 | 0.645 | 57% | 91% | 50% | 3.9% |
| Star ratings / switch at 10 | 0.743 | 0.866 | 0.691 | 66% | 84% | 40% | 3.6% |
| Gradual blend | 0.751 | 0.870 | 0.664 | 62% | 88% | 43% | 3.7% |

Difference from favorites only, 95% paired bootstrap over people:

| | Switch at 10 | Switch at 20 | Gradual blend |
|---|---|---|---|
| NDCG@5 | -0.005 [-0.011, +0.002] | -0.005 [-0.017, +0.006] | +0.003 [-0.001, +0.008] |
| Holm-adjusted p | 0.39 | 0.39 | 0.39 |
| Personalization | +0.046 [+0.043, +0.049] | +0.020 [+0.015, +0.025] | +0.019 [+0.017, +0.021] |
| In common with best rated | -0.066 [-0.071, -0.062] | -0.042 [-0.049, -0.035] | -0.029 [-0.032, -0.026] |
| Disliked share | -0.003 [-0.005, -0.001] | -0.007 [-0.011, -0.003] | -0.003 [-0.004, -0.001] |
| NDCG@5 against the same policy with shuffled stars | +0.069 | +0.075 | +0.036 |

The blend against star ratings always: +0.008 [+0.005, +0.012] NDCG@5.

![Difference by number of ratings](../reports/figures/switch_by_length.png)

![Difference in every year](../reports/figures/switch_by_year.png)

### The rules

| | Switch at 10 | Switch at 20 | Gradual blend |
|---|---|---|---|
| More accurate: +0.01 and significant | no | no | no |
| No accuracy loss: interval above -0.005 | no | no | yes |
| Personalization +0.02 and certain | yes | no (+0.0199) | no (+0.0190) |
| Less like the best rated list, better than shuffled | yes | yes | yes |
| Short histories, disliked titles, stability | yes | yes | yes |
| No year significantly worse | **no** (2016-17) | yes | yes |
| 60% of the years not negative | no (2 of 5) | no (1 of 3) | yes (4 of 5) |
| **Passes** | **no** | **no** | **no** |

### Few or no favorites

NDCG@5 against favorites only, by how many of the revealed titles the visitor liked.

| Ratings | Liked | Star ratings | Gradual blend |
|---|---|---|---|
| 5 | none (11%) | +0.019 [+0.002, +0.037] | +0.014 [+0.004, +0.024] |
| 5 | 1 or 2 (37%) | -0.013 [-0.020, -0.007] | -0.001 [-0.004, +0.002] |
| 5 | 3 or more (51%) | -0.002 [-0.007, +0.004] | +0.003 [+0.001, +0.006] |
| 10 | none (4%, 142 people) | +0.011 [-0.037, +0.060] | +0.021 [-0.014, +0.057] |
| 10 | 1 or 2 (17%) | -0.014 [-0.028, -0.001] | -0.002 [-0.011, +0.006] |
| 10 | 3 or more (78%) | -0.003 [-0.010, +0.003] | +0.006 [+0.002, +0.010] |

In the app a high rating does not create a favorite, so many visitors may rate and never mark one. Then
"favorites only" can offer nothing but the best rated list. Star ratings against that list:

| Ratings | 2012-17 (here) | 2017-18 | 2018-19 | 2019-21 | 2021-22 |
|---|---|---|---|---|---|
| 3 | +0.018 [+0.013, +0.024] | +0.015 | +0.001 | -0.002 | +0.001 |
| 10 | +0.021 [+0.013, +0.030] | +0.027 | +0.004 | +0.012 | +0.029 |
| 20 | +0.029 [+0.013, +0.046] | +0.034 | +0.018 | +0.026 | +0.041 |

The last four columns are already published numbers of the first experiment, not new runs. No rule was set
for this comparison, so it is a finding to follow up, not a decision.

### Stability

One new rating normally replaces 0.1 to 0.2 of the 5 titles. The rating that reaches a threshold replaces
0.69 (at 10) or 0.51 (at 20): 57% of the visitors see at least one title change, against 10% one rating
earlier. That is within the limit of 1, but removing a rating flips it back. The blend never replaces more
than 0.28, and near 10 ratings 0.15.

![Titles replaced by one more rating](../reports/figures/switch_stability.png)

## Recommendation

Keep favorites only, and stop tuning this. Three policies in two experiments show the same picture: the
stars carry information, and favorites already hold most of it. The blend is safe but gains 0.003, for a
second input, a count and a rule the visitor cannot see.

Two things are worth more than another formula:
- **In the product:** when someone gives a title 4.5 or 5 stars, offer the heart. The visitor decides, and
  the model gets the input it uses best.
- **As an independent experiment, later:** see below.

## Future experiment: ratings for visitors without favorites

Not started. ML tuning is paused, and the served model does not change until this has its own result.

- **Question:** when a visitor has rated titles but marked no favorite, is a list from their stars better than
  the best rated list they get today? Visitors with at least one favorite are not affected.
- **Why it is separate:** the baseline is different. The policies above were judged against favorites, this one
  against the same list for everyone.
- **What we know:** the table under [Few or no favorites](#few-or-no-favorites). It was looked at without a rule,
  so it is a reason to test and not evidence that it works. All years in it have been seen.
- **Before running:** a config of its own with the smallest number of usable ratings, the accuracy and
  disliked-title rules and the window rules. It needs data that did not suggest the idea. The test set stays
  closed, so this may have to wait for new ratings.

## Limitations

- **Small catalogs.** 28 to 43 films, against 66 in the served model. With fewer films to choose from every
  list is better by chance and policies look more alike: NDCG@5 of the best rated list is 0.72 here and
  0.56 in 2021-22. Differences here may be smaller than they would be today.
- **Few people with 20 ratings:** 553, none in 2012-13 and only 21 in 2013-14, after the rule of 10 unseen films.
- **More factors than some years have films** (32 against 28 and 30). Regularization keeps it solvable, but
  the film vectors of those years are weaker than today's.
- **The blend weight and the calibration curves come from later years** (2018-19). They are the same for
  every policy, but would not have been known at the time.
- **Not fully independent people.** About half of the visitors also appear in the first experiment, in later
  years. Without them (844): switch at 10 -0.007 [-0.016, +0.002], blend +0.001 [-0.005, +0.008].
- The first experiment found +0.02 at 20 ratings in 2017-22, this one -0.005 in 2014-17. Catalog, users and
  chance can all explain it, and this data cannot tell which.
- Favorites are ratings of 4 or more, because MovieLens has no hearts. Series are not covered.

Reproduce: `uv run python scripts/evaluate_switch.py` (about 3 minutes, one core), then
`uv run python scripts/plot_switch.py`.
