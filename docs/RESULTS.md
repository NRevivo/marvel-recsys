# Results

**Every number on this page is a validation result** (July 2021 to June 2022), except the
tuning numbers of the hybrid and the Two-Tower and the gated hybrid experiment, which use earlier
windows inside the training data. The final test results are in
[FINAL_RESULTS.md](FINAL_RESULTS.md). The protocol is described in [METHODOLOGY.md](METHODOLOGY.md),
and where the hybrid is right and wrong in [ERROR_ANALYSIS.md](ERROR_ANALYSIS.md).

## Summary

| Model (validation NDCG@5) | T0 | T1 | Rolling |
|---|---|---|---|
| Popularity (ratings ≥ 4) | 0.356 | 0.179 | 0.189 |
| Popularity (all ratings) | 0.301 | 0.153 | 0.150 |
| Bias baseline | 0.491 | 0.247 | 0.430 |
| Content-based | 0.315 | 0.348 | 0.325 |
| Item-based CF | 0.470 | 0.236 | 0.397 |
| MF, NumPy, SGD | 0.523 | 0.264 | 0.449 |
| MF, NumPy, ALS | 0.521 | 0.264 | 0.448 |
| MF, PyTorch, MSE | 0.517 | 0.261 | 0.446 |
| MF, PyTorch, BPR | 0.509 | 0.254 | 0.473 |
| **Hybrid, fixed weights** | **0.528** | **0.538** | **0.546** |
| Hybrid, adaptive weights | 0.518 | 0.532 | 0.541 |
| Two-Tower | 0.514 | 0.440 | 0.506 |

- The fixed hybrid has the highest score in all three scenarios. On T0 the gain over MF (ALS) is
  small (+0.007 ± 0.003). On T1 (+0.275 ± 0.014) and rolling (+0.098 ± 0.008) it is large and comes
  from recommending new films.
- Adapting the weights to the user's history did not help: the adaptive hybrid is below the fixed
  one in every scenario, although it was better on the tuning window.
- In the rolling scenario the gain comes from showing a new release at all, not from content
  knowledge about it (see [Ablation](#ablation-of-the-hybrid)).
- The Two-Tower is the best single model on T1 and rolling, but stays below the fixed hybrid
  (rolling -0.040 ± 0.008), and it is weak for users with only a few films
  (see [Two-Tower](#two-tower)).
- Mixing the two with a gate was tried and rejected (see [Gated hybrid](#gated-hybrid-rejected)).

## T0: films released before the cutoff (validation, 771 users, 60 films)

| Model | NDCG@5 | NDCG@10 | P@5 | R@5 | Coverage@5 | RMSE | MAE | NDCG@5 vs MF ALS |
|---|---|---|---|---|---|---|---|---|
| Popularity (ratings ≥ 4) | 0.3560 | 0.4453 | 0.1969 | 0.4335 | 0.950 | - | - | -0.1651 ± 0.0145 |
| Popularity (all ratings) | 0.3010 | 0.3572 | 0.1691 | 0.3559 | 0.967 | - | - | -0.2201 ± 0.0166 |
| Bias baseline | 0.4914 | 0.5612 | 0.2581 | 0.5819 | 0.867 | 0.7903 | 0.5935 | -0.0297 ± 0.0073 |
| Content-based | 0.3150 | 0.3764 | 0.1696 | 0.3590 | 0.967 | - | - | -0.2060 ± 0.0156 |
| Item-based CF | 0.4700 | 0.5342 | 0.2431 | 0.5614 | 0.950 | 0.7860 | 0.5863 | -0.0511 ± 0.0098 |
| MF, NumPy, SGD | 0.5225 | 0.5870 | 0.2641 | 0.6064 | 0.900 | **0.7637** | **0.5705** | +0.0014 ± 0.0040 |
| MF, NumPy, ALS | 0.5211 | 0.5876 | 0.2638 | 0.6078 | 0.900 | 0.7647 | 0.5709 | reference |
| MF, PyTorch, MSE | 0.5168 | 0.5805 | 0.2651 | 0.6011 | 0.933 | 0.7653 | 0.5710 | -0.0043 ± 0.0049 |
| MF, PyTorch, BPR | 0.5093 | 0.5751 | 0.2623 | 0.5892 | **1.000** | - | - | -0.0118 ± 0.0116 |
| Hybrid, fixed | **0.5276** | **0.5944** | 0.2669 | 0.6100 | 0.900 | - | - | +0.0065 ± 0.0033 |
| Hybrid, adaptive | 0.5180 | 0.5834 | 0.2682 | **0.6105** | 0.900 | - | - | -0.0031 ± 0.0052 |
| Two-Tower | 0.5138 | 0.5795 | **0.2698** | 0.5994 | 0.950 | - | - | not computed |

Two-Tower minus fixed hybrid on T0: -0.0138 ± 0.0116.

RMSE and MAE cover 9,151 validation ratings, 3,715 of them on films with no training rating.

## T1: films released before the window ends (validation, 1,357 users, 67 films)

| Model | NDCG@5 | NDCG@10 | R@5 | Recall@5 on films without ratings |
|---|---|---|---|---|
| Popularity (ratings ≥ 4) | 0.1792 | 0.2215 | 0.1983 | 0 |
| Popularity (all ratings) | 0.1527 | 0.1769 | 0.1645 | 0 |
| Bias baseline | 0.2474 | 0.2788 | 0.2708 | 0 |
| Content-based | 0.3479 | 0.4176 | 0.3989 | 0.4495 |
| Item-based CF | 0.2362 | 0.2647 | 0.2610 | 0 |
| MF, NumPy, SGD | 0.2640 | 0.2925 | 0.2846 | 0 |
| MF, NumPy, ALS | 0.2635 | 0.2933 | 0.2851 | 0 |
| MF, PyTorch, MSE | 0.2608 | 0.2889 | 0.2822 | 0 |
| MF, PyTorch, BPR | 0.2537 | 0.2837 | 0.2708 | 0 |
| Hybrid, fixed | **0.5381** | **0.5908** | **0.6060** | **0.8492** |
| Hybrid, adaptive | 0.5320 | 0.5845 | 0.6036 | 0.8452 |
| Two-Tower | 0.4403 | 0.5085 | 0.5061 | 0.4229 |

T1 flatters every model that can rank unreleased films. It measures how well new films are ranked
against each other, not what a live system would show.

## Rolling evaluation (validation, 2,737 requests, 1,622 users)

| Model | NDCG@5 | NDCG@10 | R@5 | R@5, 0 ratings | R@5, 50-499 | R@5, 500+ | NDCG@5 vs MF ALS |
|---|---|---|---|---|---|---|---|
| Popularity (ratings ≥ 4) | 0.1886 | 0.2509 | 0.2553 | 0 | 0.058 | 0.337 | -0.2592 ± 0.0093 |
| Popularity (all ratings) | 0.1496 | 0.1942 | 0.1963 | 0 | 0.024 | 0.279 | -0.2982 ± 0.0101 |
| Bias baseline | 0.4303 | 0.4828 | 0.5391 | 0 | 0.688 | 0.526 | -0.0175 ± 0.0038 |
| Content-based | 0.3246 | 0.3942 | 0.4386 | 0.582 | 0.416 | 0.361 | -0.1233 ± 0.0096 |
| Item-based CF | 0.3970 | 0.4506 | 0.5135 | 0 | 0.644 | 0.497 | -0.0508 ± 0.0050 |
| MF, NumPy, SGD | 0.4489 | 0.4990 | 0.5591 | 0 | 0.692 | 0.543 | +0.0010 ± 0.0019 |
| MF, NumPy, ALS | 0.4478 | 0.4988 | 0.5592 | 0 | 0.686 | 0.544 | reference |
| MF, PyTorch, MSE | 0.4455 | 0.4964 | 0.5577 | 0 | 0.692 | 0.540 | -0.0023 ± 0.0021 |
| MF, PyTorch, BPR | 0.4734 | 0.5213 | 0.5760 | 0 | **0.828** | 0.537 | +0.0256 ± 0.0066 |
| Hybrid, fixed | **0.5455** | **0.5989** | **0.6739** | 0.995 | 0.654 | 0.528 | +0.0977 ± 0.0076 |
| Hybrid, adaptive | 0.5408 | 0.5923 | 0.6738 | **0.997** | 0.668 | 0.529 | +0.0929 ± 0.0079 |
| Two-Tower | 0.5055 | 0.5596 | 0.6411 | 0.527 | 0.722 | **0.563** | +0.0577 ± 0.0076 |

Liked films by ratings at the last refit: 376 with none, 19 with 1-49 (too few to report), 500 with
50-499, 3,486 with 500 or more.

- **The gain and its price.** On the 376 requests where the user liked a film with no ratings, the
  fixed hybrid scores 0.876 and MF 0.034. On the other 2,361 it loses 0.021 ± 0.002, because the
  new film takes a place in the list.
- **BPR** beats the other MF variants here, mainly on recent films. It was not moved into the
  hybrid: that choice would have been made on validation.
- **Users with no history** (3,645 requests): bias baseline 0.378, Two-Tower 0.365,
  adaptive hybrid 0.361, popularity 0.305. The bias baseline alone is the better choice for them.

## Ablation of the hybrid

Change in validation NDCG@5 when one part of the adaptive hybrid is removed or replaced:

| Variant | T0 | T1 | Rolling |
|---|---|---|---|
| No content on new films (all score the same) | 0 | **-0.1781 ± 0.0091** | -0.0012 ± 0.0014 |
| No content at all | -0.0060 ± 0.0033 | **-0.1713 ± 0.0092** | -0.0036 ± 0.0021 |
| Min-max scaling instead of calibration | -0.0009 ± 0.0070 | **-0.1268 ± 0.0111** | **-0.0647 ± 0.0068** |
| No separate calibration for new films | 0 | -0.0616 ± 0.0090 | -0.0365 ± 0.0043 |
| Bias baseline instead of MF | -0.0167 ± 0.0042 | -0.0073 ± 0.0026 | -0.0164 ± 0.0025 |
| No content on rated films | -0.0060 ± 0.0033 | +0.0055 ± 0.0029 | -0.0026 ± 0.0018 |
| Gradual trust in new films ($c_i$ = 10) | -0.0032 ± 0.0012 | 0.0000 ± 0.0004 | -0.0027 ± 0.0012 |
| No user-history weight (= fixed hybrid) | +0.0096 ± 0.0050 | +0.0061 ± 0.0030 | +0.0047 ± 0.0023 |

- **Content matters when several new films compete** (seven on T1). With monthly refits there is
  almost never more than one film without ratings, so there is nothing for content to rank and an
  equal score for every new film works as well.
- **Calibration is essential.** Min-max scaling gives every component the same range whatever its
  quality.
- **MF** gives a small, consistent gain over the bias baseline.
- **User-history weighting** should be dropped; the fixed hybrid is the recommended model.

### Tuning window (2018-07 to 2019-06, inside the training data, 4,043 requests)

| α (weight of CF), fixed hybrid | 0.0 | 0.2 | 0.4 | 0.6 | 0.7 | 0.8 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|---|---|
| NDCG@5 | 0.3682 | 0.4914 | 0.5492 | 0.5724 | 0.5739 | **0.5759** | 0.5753 | 0.5732 |

The best adaptive setting reached 0.5838 (+0.0079 ± 0.0020 over fixed). That gain did not carry
over to validation.

### Calibration on validation (rolling)

| Component | Mean predicted | Observed | Calibration error |
|---|---|---|---|
| MF | 0.045 | 0.041 | 0.007 |
| Bias baseline | 0.046 | 0.041 | 0.012 |
| Content, films with ratings | 0.049 | 0.041 | 0.008 |
| Content, new films | 0.220 | 0.367 | **0.147** |
| Adaptive hybrid | 0.048 | 0.045 | 0.007 |

The curve for new films is too low, so its output should not be shown to users as a probability.

## Matrix factorization search (validation, 3 seeds)

| Solver | k | λ | T0 NDCG@5 (mean ± sd) | T1 NDCG@5 (mean ± sd) | Validation RMSE | Final J |
|---|---|---|---|---|---|---|
| ALS | 8 | 0.02 | 0.4220 ± 0.0077 | 0.2101 ± 0.0038 | 0.8186 | 0.1035 |
| ALS | 8 | 0.1 | 0.5119 ± 0.0041 | 0.2577 ± 0.0020 | 0.7663 | 0.1837 |
| ALS | 32 | 0.02 | 0.4596 ± 0.0064 | 0.2321 ± 0.0032 | 0.7891 | 0.0612 |
| ALS | 32 | 0.1 | 0.5209 ± 0.0019 | 0.2633 ± 0.0008 | 0.7644 | 0.1791 |
| SGD | 8 | 0.02 | 0.4447 ± 0.0030 | 0.2227 ± 0.0010 | 0.8055 | 0.1059 |
| SGD | 8 | 0.1 | 0.5114 ± 0.0079 | 0.2581 ± 0.0038 | 0.7664 | 0.1849 |
| SGD | 32 | 0.02 | 0.4612 ± 0.0068 | 0.2326 ± 0.0044 | 0.7902 | 0.0622 |
| **SGD** | **32** | **0.1** | **0.5222 ± 0.0006** | **0.2638 ± 0.0002** | **0.7644** | 0.1801 |

λ = 0.02 overfits: with k = 32, training RMSE is 0.15 and validation RMSE 0.79. SGD ends 0.6% above
ALS in J for the chosen setting and ranks the same.

![Training curves: objective, gradient norm and size of the factor term](../reports/figures/mf_training_curves.png)

### PyTorch variants (validation, k = 32)

| Loss | Positives | λ | Seeds | T0 NDCG@5 | T1 NDCG@5 |
|---|---|---|---|---|---|
| MSE | - | 0.1 | 42 / 0 / 1 | 0.5168 / 0.5217 / 0.5225 | 0.2608 / 0.2635 / 0.2643 |
| BPR | any rating | 0.01 | 42 / 0 / 1 | 0.4497 / 0.4420 / 0.4512 | 0.2251 / 0.2206 / 0.2245 |
| BPR | any rating | 0.1 | 42 / 0 / 1 | 0.4731 / 0.4713 / 0.4702 | 0.2374 / 0.2365 / 0.2359 |
| BPR | rating ≥ 4 | 0.01 | 42 | **0.5093** | **0.2537** |
| BPR | rating ≥ 4 | 0.1 | 42 | 0.4801 | 0.2412 |

## Two-Tower

### Building it step by step

Each step adds one part to the one before. The step and the kind of history were chosen on the
tuning window (2018-07 to 2019-06, inside the training data). The validation columns were computed
afterwards, with past-ratings history, and changed nothing.

| Step | Tuning NDCG@5, history = other ratings | Tuning NDCG@5, history = past ratings | Validation T0 (3 seeds) | Validation T1 (3 seeds) |
|---|---|---|---|---|
| 1. Film embeddings only | 0.4721 | 0.4896 | 0.5151 | 0.2585 |
| 2. + content features | 0.5135 | 0.5297 | 0.5139 | 0.4428 |
| **3. + age of the film** | 0.5204 | **0.5368** | 0.5144 | 0.4386 |
| 4. + MLP in each tower | 0.5163 | 0.5315 | 0.5094 | 0.3417 |
| 5. + dropout 0.2 | 0.5191 | 0.5231 | 0.5034 | 0.3535 |

- **Content features** let the model rank films nobody rated, the largest step.
- **The MLP and dropout did not help.** The linear version is ahead of the MLP by 0.005 ± 0.004 on
  the tuning window and clearly ahead on T1. With about 70 films there is little for a deeper
  network to learn.
- **Only past ratings as history** is better in every step on the tuning window. It is also what
  the model sees in use.
- On the tuning window the chosen model is 0.039 ± 0.006 below the fixed hybrid, a comparison that
  favors the hybrid, which was calibrated on that window.

### Against the other models

- **Rolling:** +0.032 ± 0.007 over BPR, the next best single model, and -0.040 ± 0.008 against the
  fixed hybrid. It recommends liked new films less often (recall 0.527 against 0.995) and is
  better on films with ratings (0.563 against 0.528 for films with 500 or more).
- **T0:** level with the MF models.
- **Speed:** one fit on the T0 training data takes about 15 seconds on two cores.

### A user with only a few picks

Onboarding is simulated with 584 T0 users who liked at least five films: their ratings are removed
from training and replaced by 1, 3 or 5 random films they had liked.

| Model (validation NDCG@5) | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| Popularity (ratings ≥ 4) | 0.391 | 0.391 | 0.391 |
| Bias baseline | 0.517 | 0.517 | 0.517 |
| Content-based | 0.299 | 0.295 | 0.325 |
| MF, NumPy, ALS | 0.518 | 0.520 | 0.520 |
| Hybrid, fixed | 0.521 | 0.522 | 0.527 |
| Hybrid, adaptive | **0.522** | **0.523** | **0.528** |
| Two-Tower | 0.392 | 0.471 | 0.506 |

**The Two-Tower needs more history than onboarding gives.** With three picks it is 0.051 ± 0.015
below the fixed hybrid and 0.046 ± 0.016 below the bias baseline. The result does not come from the
simulated users being in the training data: trained without them and given the picks only at
prediction time, it scores 0.398 / 0.478 / 0.502. Given the full history of the same unseen users
it scores 0.553, so building a user vector without retraining works once there is enough history.

Limits: these are experienced users with most of their history hidden, not true newcomers, and the
picks are random liked films.

## Gated hybrid (rejected)

**Question:** does the fixed hybrid improve if the Two-Tower gets a weight g that grows with the
user's history and the film's popularity? Formula, windows and rules:
[METHODOLOGY.md](METHODOLOGY.md#gated-hybrid-experiment).

**Answer: not under the rules set in advance.** The chosen gate failed two of four criteria on
window B. The experiment stopped there: window C, validation and the test set were not used. The
fixed hybrid stays the default.

### Best gate of every form

Chosen on window A, then applied unchanged to window B. Brackets: 95% bootstrap interval of the
difference from the fixed hybrid.

| Form | g_max | c_u | c_i | A, selection (4,043 requests) | B, confirmation (4,043 requests) | B, minus constant gate |
|---|---|---|---|---|---|---|
| Fixed hybrid (g = 0) | 0 | - | - | 0.5848 | 0.5759 | -0.0193 [-0.0234, -0.0153] |
| Constant | 0.25 | 0 | 0 | 0.5963, +0.0115 [0.0071, 0.0159] | 0.5952, +0.0193 [0.0153, 0.0234] | - |
| User | 0.5 | 20 | 0 | 0.5965, +0.0117 [0.0076, 0.0158] | 0.5949, +0.0190 [0.0152, 0.0228] | -0.0004 [-0.0022, 0.0016] |
| **Item (chosen)** | 0.5 | 0 | 500 | **0.5989**, +0.0140 [0.0084, 0.0196] | 0.5970, +0.0211 [0.0159, 0.0263] | +0.0017 [-0.0014, 0.0049] |
| Both | 1 | 20 | 500 | 0.5984, +0.0136 [0.0085, 0.0187] | 0.5992, +0.0233 [0.0186, 0.0282] | +0.0039 [0.0011, 0.0068] |
| Two-Tower alone | - | - | - | 0.5400, -0.0448 [-0.0563, -0.0332] | 0.5368, -0.0391 [-0.0511, -0.0272] | -0.0584 [-0.0691, -0.0480] |

![The gate of every form](../reports/figures/gated_hybrid_gate.png)

### Criteria on window B

| Criterion | Result | |
|---|---|---|
| Better than the fixed hybrid (2 standard errors, interval above 0) | +0.0211 ± 0.0026 | pass |
| Better than a constant gate (interval above 0) | +0.0017 [-0.0014, 0.0049] | **fail** |
| Recall on films with no ratings falls by at most 0.02 | -0.006 (0.989 against 0.994) | pass |
| Not worse for simulated users with 3 picks | -0.0505 [-0.0626, -0.0380] | **fail** |

### Why it was rejected although overall NDCG@5 improved

The chosen gate raised NDCG@5 on window B from 0.576 to 0.597, and that gain is statistically clear.
It was still rejected, for two reasons:

1. **The average leaves out the users the app starts with.** Every request in the windows comes from
   a user with at least 5 ratings. The app's first screen asks a new user for a few picks, and for
   simulated users with 3 picks the gate lowers NDCG@5 from 0.692 to 0.641.
2. **The gain is not shown to come from adapting.** A constant weight reaches 0.595. The remaining
   0.002 could be chance, so the more complex model has not earned its place.

Both rules were written before the run, so they were not relaxed after a good average. Requiring the
whole interval above 0 against the constant gate is a strict reading of the plan, but the verdict
does not depend on it: the picks criterion fails either way.

### Users with only a few picks

1,058 users known at the start of window B, their history replaced by 1, 3 or 5 films they had liked.

| Gate (NDCG@5) | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| Fixed hybrid | 0.694 | 0.692 | 0.684 |
| Constant | 0.644 | 0.668 | 0.670 |
| User | 0.692 | 0.690 | 0.683 |
| **Item (chosen)** | 0.603 | 0.641 | 0.657 |
| Both | 0.694 | 0.692 | 0.684 |

These numbers are not comparable with the 584 validation users above: other users, films and window.

### By user history and film popularity

| Ratings of the user | Requests in B | Fixed hybrid | Item gate | Two-Tower | Item gate minus fixed |
|---|---|---|---|---|---|
| 5-9 | 633 | 0.402 | 0.406 | 0.323 | +0.004 [-0.011, 0.019] |
| 10-19 | 1,070 | 0.483 | 0.510 | 0.426 | +0.026 [0.014, 0.038] |
| 20-49 | 2,301 | 0.661 | 0.685 | 0.641 | +0.023 [0.018, 0.029] |
| 50 or more | 39 | 0.892 | 0.911 | 0.920 | +0.019 [0.000, 0.050] |

| Ratings of the liked film | Liked films in B | Fixed hybrid | Item gate | Two-Tower | Item gate minus fixed |
|---|---|---|---|---|---|
| 0 | 359 | 0.994 | 0.989 | 0.649 | -0.006 [-0.017, 0.005] |
| 50-499 | 822 | 0.788 | 0.799 | 0.693 | +0.011 [0.000, 0.022] |
| 500-1,999 | 1,689 | 0.780 | 0.798 | 0.728 | +0.018 [0.007, 0.029] |
| 2,000-4,999 | 1,764 | 0.578 | 0.616 | 0.622 | +0.038 [0.022, 0.054] |
| 5,000 or more | 1,856 | 0.391 | 0.413 | 0.449 | +0.022 [0.007, 0.037] |

NDCG@5 in the first table, recall@5 in the second. Window A is in the figures.

![Performance by bucket](../reports/figures/gated_hybrid_performance.png)

![Difference from the fixed hybrid by bucket](../reports/figures/gated_hybrid_difference.png)

### What it shows

- **Mixing the two models helps users with history.** Every gate beat the fixed hybrid by about
  0.02 on window B, although the hybrid was calibrated on that window.
- **Most of that gain is plain averaging.** A constant weight of 0.25 gives 0.0193 of the 0.0211.
- **The chosen gate ignores the user's history,** so for a popular film it trusts the Two-Tower as
  much after 3 picks as after 40 ratings. That is where the Two-Tower is weakest.
- **The selection could not see this.** No request in window A has a user with fewer than 5 ratings.
  The picks criterion caught it.
- **Hypothesis, not a result:** the gate on both counts was better than a constant gate on window B
  and about level with the fixed hybrid on picks (-0.0003 [-0.0052, 0.0046] at 3 picks, still below
  0). It was not the gate chosen in advance, and switching to it now would be choosing on window B.
  Testing it needs data this experiment has not used.

Limits: the fixed hybrid's settings and the Two-Tower's design were chosen on window B. The idea of
the gate came from validation results by film popularity.

## Star ratings (not in the model)

Real star ratings against favorites only, on simulated visitors: more personal lists (0.457 → 0.607),
no reliable accuracy gain with 3 to 10 ratings (+0.002 [-0.002, +0.006]), and a gain with 20. The served
model is unchanged. Full results: [RATINGS.md](RATINGS.md).

A follow-up on 2012-17 tested switching to stars at 10 or 20 ratings and a gradual blend. None passed its
rules; the blend came closest (+0.003 [-0.001, +0.008]): [RATING_SWITCH.md](RATING_SWITCH.md).

## Limitations

- These are validation results. Scores of the single models are optimistic after more than 110
  settings tried.
- Differences of about two standard errors, such as fixed vs adaptive, are weak evidence each; the
  direction is the same in all three scenarios.
- The rolling evaluation over-represents new releases, and its near-perfect cold recall mostly
  reflects one new film shown to almost everyone.
- Series are not evaluated: MovieLens has no ratings for them.

See [METHODOLOGY.md](METHODOLOGY.md#7-limitations) for limits of the data and protocol, and
[Reproducibility](METHODOLOGY.md#8-reproducibility) to regenerate these tables.
