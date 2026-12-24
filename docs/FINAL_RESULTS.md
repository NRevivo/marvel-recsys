# Final results on the test set

The test set, July 2022 to October 2023, was scored **once**, on 24 December 2026, with the
[protocol](FINAL_EVALUATION.md) that had been fixed and committed before. No setting was changed for it or after it.

> **Outcome: confirmed.** The fixed hybrid passes all four predefined comparisons: better than popularity, the bias baseline and (with
> new films) content, and non-inferior to MF (ALS). On films that were already out, the
> differences are about the same as on validation. With new releases it still leads, but by much less than on validation.

| | Users | Films | New films | Likes |
|---|---|---|---|---|
| **T0**, primary: films released before the window | 1,023 | 67 | 0 | 2,576 |
| **T1**: also films released during the window | 1,403 | 72 | 5 | 3,579 |

These are **offline** results: the model ranks films for past MovieLens users, and the list is compared with what they rated later.
They are not measurements of the live application or of its visitors.

Another 4,636 users of this period had fewer than 5 ratings in the history and are not scored.

## The four comparisons

Main metric NDCG@5, the same users for both models. The first two number columns are the scores.

| | Baseline | Criterion | Hybrid | Baseline | Absolute | Relative | 95% interval | Adjusted p | Result |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Popularity (ratings ≥ 4), T0 | better | 0.5602 | 0.2905 | +0.2697 | +92.8% | +0.2431 to +0.2964 | 0.0004 | **passes** |
| 2 | Bias baseline, T0 | better | 0.5602 | 0.5216 | +0.0386 | +7.4% | +0.0261 to +0.0515 | 0.0004 | **passes** |
| 3 | MF (ALS), T0 | non-inferior, margin 0.01 | 0.5602 | 0.5537 | +0.0065 | +1.2% | +0.0013 to +0.0119 | 0.0004 | **passes** |
| 4 | Content-based, T1 | better | 0.4457 | 0.3339 | +0.1118 | +33.5% | +0.0922 to +0.1319 | 0.0004 | **passes** |

![The four comparisons on validation and test](../reports/figures/final_comparisons.png)

One-sided paired sign-flip test, 10,000 permutations, Holm's correction, threshold 0.025. With 10,000 random permutations
the smallest possible p-value is 1 / 10,001, about 0.0001. All four comparisons reached it: no permutation gave a mean as high as the real one.
Holm multiplies the smallest of four by 4, which gives 0.0004, the lowest adjusted value possible here. The true p-values may be
smaller; equal values do not mean equally strong effects. The intervals come from a bootstrap over users.

**Comparison 3 shows non-inferiority, not superiority.** The question fixed in advance was whether the hybrid loses 0.01 or more against MF (ALS)
on known films. It does not. The interval also happens to lie above zero, but superiority was not among the four hypotheses, so it
is not claimed. The observed difference is small, 0.0065.

## All models

**T0: films already released**

| Model | NDCG@5 | NDCG@10 | P@5 | R@5 | P@10 | R@10 | Coverage@5 | Hybrid minus model, NDCG@5 (95% interval) |
|---|---|---|---|---|---|---|---|---|
| **Hybrid (fixed)** | 0.5602 | 0.6202 | 0.2581 | 0.6301 | 0.1808 | 0.8009 | 0.9254 |  |
| Hybrid (adaptive) | 0.5544 | 0.6112 | 0.2585 | 0.6300 | 0.1791 | 0.7936 | 0.9254 | +0.0058 (-0.0024 to +0.0139) |
| MF NumPy (ALS) | 0.5537 | 0.6151 | 0.2567 | 0.6259 | 0.1803 | 0.8011 | 0.9403 | +0.0065 (+0.0013 to +0.0119) |
| MF PyTorch (MSE) | 0.5514 | 0.6113 | 0.2565 | 0.6259 | 0.1792 | 0.7984 | 0.9552 | +0.0088 (+0.0006 to +0.0169) |
| Two-Tower | 0.5460 | 0.6052 | 0.2559 | 0.6212 | 0.1799 | 0.7914 | 0.9403 | +0.0142 (-0.0055 to +0.0346) |
| MF NumPy (SGD) | 0.5449 | 0.6082 | 0.2542 | 0.6257 | 0.1806 | 0.8052 | 0.9254 | +0.0154 (+0.0081 to +0.0226) |
| MF PyTorch (BPR) | 0.5297 | 0.5887 | 0.2446 | 0.6010 | 0.1725 | 0.7702 | 0.9851 | +0.0305 (+0.0095 to +0.0521) |
| Bias baseline | 0.5216 | 0.5838 | 0.2450 | 0.5965 | 0.1747 | 0.7718 | 0.9104 | +0.0386 (+0.0261 to +0.0515) |
| Item-based CF | 0.4638 | 0.5323 | 0.2239 | 0.5483 | 0.1654 | 0.7407 | 0.9701 | +0.0964 (+0.0803 to +0.1125) |
| Content-based | 0.3162 | 0.3813 | 0.1683 | 0.3950 | 0.1312 | 0.5814 | 0.9851 | +0.2441 (+0.2203 to +0.2673) |
| Popularity (liked count) | 0.2905 | 0.3628 | 0.1615 | 0.3385 | 0.1354 | 0.5468 | 0.9552 | +0.2697 (+0.2431 to +0.2964) |
| Popularity (rating count) | 0.2261 | 0.2770 | 0.1310 | 0.2574 | 0.1070 | 0.4085 | 0.9701 | +0.3342 (+0.3062 to +0.3623) |

**T1: new releases included**

| Model | NDCG@5 | NDCG@10 | P@5 | R@5 | P@10 | R@10 | Coverage@5 | R@5, new films | Hybrid minus model, NDCG@5 (95% interval) |
|---|---|---|---|---|---|---|---|---|---|
| **Hybrid (fixed)** | 0.4457 | 0.5302 | 0.2164 | 0.5359 | 0.1676 | 0.7569 | 0.5972 | 0.8980 |  |
| Hybrid (adaptive) | 0.4371 | 0.5263 | 0.2140 | 0.5236 | 0.1680 | 0.7573 | 0.3611 | 0.9085 | +0.0086 (+0.0035 to +0.0139) |
| Two-Tower | 0.3753 | 0.4535 | 0.2304 | 0.5368 | 0.1728 | 0.7478 | 0.6667 | 0.5543 | +0.0704 (+0.0497 to +0.0914) |
| MF NumPy (ALS) | 0.3597 | 0.3984 | 0.1872 | 0.3833 | 0.1314 | 0.4985 | 0.9306 | 0.0000 | +0.0860 (+0.0577 to +0.1142) |
| MF PyTorch (MSE) | 0.3577 | 0.3955 | 0.1870 | 0.3834 | 0.1306 | 0.4973 | 0.9306 | 0.0000 | +0.0880 (+0.0598 to +0.1165) |
| MF NumPy (SGD) | 0.3538 | 0.3938 | 0.1853 | 0.3830 | 0.1317 | 0.5014 | 0.9306 | 0.0000 | +0.0919 (+0.0641 to +0.1203) |
| MF PyTorch (BPR) | 0.3438 | 0.3805 | 0.1783 | 0.3672 | 0.1258 | 0.4769 | 0.9306 | 0.0000 | +0.1019 (+0.0714 to +0.1329) |
| Bias baseline | 0.3383 | 0.3774 | 0.1786 | 0.3649 | 0.1274 | 0.4791 | 0.9306 | 0.0000 | +0.1074 (+0.0795 to +0.1354) |
| Content-based | 0.3339 | 0.4138 | 0.1708 | 0.4026 | 0.1396 | 0.6201 | 0.9306 | 0.5058 | +0.1118 (+0.0922 to +0.1319) |
| Item-based CF | 0.3004 | 0.3437 | 0.1632 | 0.3341 | 0.1206 | 0.4586 | 0.9306 | 0.0000 | +0.1453 (+0.1172 to +0.1728) |
| Popularity (liked count) | 0.1913 | 0.2367 | 0.1177 | 0.2093 | 0.0987 | 0.3402 | 0.9306 | 0.0000 | +0.2544 (+0.2272 to +0.2817) |
| Popularity (rating count) | 0.1498 | 0.1820 | 0.0955 | 0.1593 | 0.0780 | 0.2558 | 0.9306 | 0.0000 | +0.2959 (+0.2695 to +0.3221) |

The last column is description, not a test: 11 comparisons per table without correction. The hybrid row is the reference.

**Error of the predicted ratings in stars (lower is better)**

| Model | RMSE validation | RMSE test | MAE validation | MAE test |
|---|---|---|---|---|
| Bias baseline | 0.7903 | 0.8182 | 0.5935 | 0.6135 |
| Item-based CF | 0.7860 | 0.8189 | 0.5863 | 0.6078 |
| MF NumPy (SGD) | 0.7637 | 0.7958 | 0.5705 | 0.5918 |
| MF NumPy (ALS) | 0.7647 | 0.7965 | 0.5709 | 0.5922 |
| MF PyTorch (MSE) | 0.7653 | 0.7986 | 0.5710 | 0.5935 |

**NDCG@5 by history length, T0**

| Ratings in the history | Users | Hybrid | MF (ALS) | Two-Tower | Bias baseline | Popularity |
|---|---|---|---|---|---|---|
| 5-9 | 168 | 0.4212 | 0.4107 | 0.3131 | 0.3698 | 0.1959 |
| 10-19 | 264 | 0.4665 | 0.4514 | 0.4125 | 0.4089 | 0.2361 |
| 20-49 | 525 | 0.6215 | 0.6191 | 0.6481 | 0.5911 | 0.3127 |
| 50+ | 66 | 0.8009 | 0.8077 | 0.8609 | 0.8057 | 0.5734 |

## Does it generalize?

![NDCG@5 of every model on validation and test](../reports/figures/final_models.png)

| Model | T0 validation | T0 test | Change | T1 validation | T1 test | Change |
|---|---|---|---|---|---|---|
| Hybrid (fixed) | 0.5276 | 0.5602 | +0.0326 | 0.5381 | 0.4457 | -0.0924 |
| Hybrid (adaptive) | 0.5180 | 0.5544 | +0.0364 | 0.5320 | 0.4371 | -0.0949 |
| MF NumPy (ALS) | 0.5211 | 0.5537 | +0.0326 | 0.2635 | 0.3597 | +0.0962 |
| MF PyTorch (MSE) | 0.5168 | 0.5514 | +0.0346 | 0.2608 | 0.3577 | +0.0969 |
| Two-Tower | 0.5138 | 0.5460 | +0.0322 | 0.4403 | 0.3753 | -0.0650 |
| MF NumPy (SGD) | 0.5225 | 0.5449 | +0.0224 | 0.2640 | 0.3538 | +0.0898 |
| MF PyTorch (BPR) | 0.5093 | 0.5297 | +0.0204 | 0.2537 | 0.3438 | +0.0901 |
| Bias baseline | 0.4914 | 0.5216 | +0.0302 | 0.2474 | 0.3383 | +0.0909 |
| Item-based CF | 0.4700 | 0.4638 | -0.0062 | 0.2362 | 0.3004 | +0.0642 |
| Content-based | 0.3150 | 0.3162 | +0.0012 | 0.3479 | 0.3339 | -0.0140 |
| Popularity (liked count) | 0.3560 | 0.2905 | -0.0655 | 0.1792 | 0.1913 | +0.0121 |
| Popularity (rating count) | 0.3010 | 0.2261 | -0.0749 | 0.1527 | 0.1498 | -0.0029 |

| Hybrid minus | Validation | Test | Relative, validation | Relative, test |
|---|---|---|---|---|
| Popularity (ratings ≥ 4), T0 | +0.1716 | +0.2697 | +48.2% | +92.8% |
| Bias baseline, T0 | +0.0362 | +0.0386 | +7.4% | +7.4% |
| MF (ALS), T0 | +0.0065 | +0.0065 | +1.2% | +1.2% |
| Content-based, T1 | +0.1902 | +0.1118 | +54.7% | +33.5% |

- **On known films, yes.** The differences to the bias baseline (+0.039) and to MF (+0.0065) are about the same as on validation. The order of
  the 12 models is nearly the same too (rank correlation 0.92). There is no sign that the choices were fitted to the validation year.
- **The higher T0 scores are not an improvement of the model.** Most models went up. Users, films and period are different:
  *No Way Home* had become a known film with many ratings, and 29% of the users liked it in the window. Compare models within one period, not
  one model between periods.
- **With new releases, partly.** The hybrid falls from 0.538 to 0.446 and its lead over content from 55% to 33%. Its lead over
  MF (ALS) in T1 falls from +0.275 to +0.086. It is still first.

## Negative findings

1. **The hybrid does not know which new film will be liked.** New films take 72% of its places in T1, the same as on validation, but this time they are
   only 28% of the likes (40% on validation). *Thor: Love and Thunder* is recommended to 93% of the users and liked by 8%. On validation
   one very popular film, *No Way Home*, made up for this weakness. The [error analysis](ERROR_ANALYSIS.md) had named it before the test.
2. **Other models lead on other metrics.** In T1 the Two-Tower has higher Precision@5 (0.230 against 0.216) and slightly higher Recall@5. The hybrid is
   ahead in NDCG because it puts the liked films higher. In T0 both NumPy MF models have slightly higher Recall@10, and the adaptive hybrid slightly higher Precision@5.
3. **For long histories the hybrid is not the best.** The Two-Tower scores higher from 20 ratings on (0.648 against 0.622, and 0.861 against 0.801
   for the 66 users with 50 or more), and lower below that. It was not tested whether this difference is more than chance.
4. **The gain over popularity looks larger than it is.** Popularity counts all ratings ever given, so it is slow: it recommends *No Way Home*
   to 5% of the users. The bias baseline is the harder comparison, and there the gain is 7.4%.
5. **Personalization adds little beyond "good films".** The bias baseline, one list for everybody apart from the films already rated, reaches 93% of
   the hybrid's NDCG@5 on T0.
6. **Fewer films are ever shown.** In T1 the hybrid uses 60% of the catalog in its five places; MF uses 93%.

## Limitations

- **Five new films.** The statistics treat users as the sample. Comparison 4 is a clear result for these five films, not for new films in general.
- **T1 ranks films before their release**, which a live app would rarely do. It favors the models that can score a film without ratings.
- **Only users with a history:** at least 5 Marvel ratings on MovieLens. The app's visitors, who pick a few favorites, were not tested, and
  neither was the arrangement in shelves.
- **Not rated counts as not liked.** On validation, 64% of the recommended films were never rated in the window.
- **The two periods are not independent.** 522 of the 1,403 test users were also in the validation set.
- **One seed.** On validation, the order of the rows alone moved models trained with SGD by up to 0.006.
- **Known before the test:** the number of ratings in the test period, and character roles written by hand in 2026.

## Verification

- All 42 frozen files had the same fingerprints before and after the run. It took 10 minutes on 1.2 cores on average.
- NDCG@5 computed again from the saved lists gives the same value for every user, and a paired t-test gives the same four decisions.
- The section "Negative findings" and the validation comparison were written after the test. They are exploratory.

Numbers: [final_test.json](../reports/reference/final_test.json), [final_rehearsal.json](../reports/reference/final_rehearsal.json) and
[final_comparison.json](../reports/reference/final_comparison.json). Tables and figures: `uv run python scripts/summarize_final.py`.
