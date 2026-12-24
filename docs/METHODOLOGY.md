# Methodology

How the models are trained, tuned and compared. Results are in [RESULTS.md](RESULTS.md), the code
map in [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Data

- **Ratings:** MovieLens-32M (release of 2023-10-13). Marvel films only: 696,185 ratings from
  97,617 users on 72 films.
- **Which number is which:**

  | Ratings | Users | Films | What they are |
  |---|---|---|---|
  | 696,185 | 97,617 | 72 | Every rating of a Marvel film, 1998 to October 2023 |
  | 581,725 | 39,670 | 72 | The same, users with ≥ 5 ratings only. Used in the EDA, not by any model |
  | 527,853 | 37,118 | 67 | Before 2022-07-01, after all rules: trains the served model |
  | 483,802 | 34,934 | 60 | Before 2021-07-01, after all rules: trains the models compared in the results |

- **Catalog:** 82 theatrical films and 36 series based on Marvel comics, matched by IMDb id and
  checked against IMDb's title list. Series have no MovieLens ratings, so they are never part of
  the reported metrics.
- **Release dates:** earliest theatrical release from TMDB, checked against Wikidata. Ratings dated
  before a film's release (513) are dropped.
- **Content features:** characters with a role per title (lead, major, supporting, cameo), IMDb
  genres and eight style scores. These files were never edited to improve a metric.

## 2. Split

One global time cutoff:

| Part | Period | Use |
|---|---|---|
| Train | before 2021-07-01 | fitting |
| Validation | 2021-07-01 to 2022-06-30 | model selection, and every result except the final one |
| Test | 2022-07-01 to 2023-10-13 | scored once, at the end ([results](FINAL_RESULTS.md)) |

A split per user would let a model learn from ratings given after another user's test ratings.
The activity rules (users with ≥ 5 ratings, films with ≥ 50, repeated until both hold) use the
training history only. That leaves 483,802 training ratings from 34,934 users on 60 films.

## 3. Evaluation

A film is **relevant** if the user rated it ≥ 4 in the evaluated period. Models rank every
available film the user has not rated (no sampled negatives). The main metric is NDCG@5; Precision
and Recall at 5 and 10, coverage, RMSE and MAE are secondary.

$$\mathrm{NDCG@}k = \frac{\sum_{r=1}^{k} \mathrm{rel}_r / \log_2(r+1)}{\sum_{r=1}^{\min(|R|,k)} 1/\log_2(r+1)}$$

### Three scenarios

| | T0 (primary) | T1 | Rolling |
|---|---|---|---|
| Question | Who ranks existing films best? | Who can also rank films to be released soon? | What would a live system achieve? |
| Models fitted | once, at 2021-07-01 | once, at 2021-07-01 | at the start of each of 12 months |
| Films in the list | released before the cutoff (60) | released before the window ends (67) | released by the day of the request |
| Unit | user (771) | user (1,357) | user and day (2,737 requests, 1,622 users) |
| Limitation | no cold-start case | recommends films before they exist | only days on which a user rated something |

In the rolling scenario a model sees only ratings made before its refit. Films the user rated
earlier in the month are removed from the list. A film's first ratings are kept (no minimum of 50).
Recall is reported by the number of ratings a film had at the last refit: 0 (cold start), 1-49,
50-499, 500+.

Users with no usable history are counted apart. T0 and T1 skip them (3,934 users); the rolling
evaluation scores the models that have an answer for them.

### Comparing models

Differences are paired: same users, same films. The ± value is one standard error of the mean
difference. In the rolling scenario it is clustered by user, because requests of one user are not
independent.

## 4. Models

| Model | Score for user u and film i |
|---|---|
| Popularity | number of ratings ≥ 4 (or of all ratings) |
| Bias baseline | $\mu + b_u + b_i$ |
| Content-based | cosine between the film and the mean vector of the films the user liked |
| Item-based CF | bias baseline + similarity-weighted residuals of the 30 nearest rated films |
| Matrix factorization | $\mu + b_u + b_i + p_u^\top q_i$ |
| Two-Tower | $f_U(H_u)^\top f_I(i) + b_i + a_{age(i)}$ |

Matrix factorization minimizes, over the N training ratings,

$$J = \frac{1}{N}\sum_{(u,i)} \tfrac12\left[(r_{ui}-\hat r_{ui})^2 + \lambda_f(\lVert p_u\rVert^2+\lVert q_i\rVert^2) + \lambda_b(b_u^2+b_i^2)\right]$$

- **NumPy, SGD:** hand-derived gradients. The learning rate is halved when J stops improving;
  training ends after the third halving brings no gain.
- **NumPy, ALS:** the same J, solved exactly one block at a time. It serves as a convergence check
  and as the collaborative part of the hybrid.
- **PyTorch, MSE:** the same J with autograd and Adam.
- **PyTorch, BPR:** learns that a liked film ranks above an unrated one. Negatives are films
  already released when the positive rating was given.

### Two-Tower

- **User tower.** $H_u$ is the user's history: films marked liked (≥ 4) or not. Each such pair has a
  learned vector and the user is their mean. There is no parameter per user, so a new user gets a
  vector without retraining.
- **Item tower.** $f_I(i) = e_i + W x_i$: a learned vector per film plus a linear map of its content
  features. A film with no ratings uses only $W x_i$. During training each film loses $e_i$ and
  $b_i$ in 20% of the batches, so the features learn to work alone.
- **Age.** $a$ is one learned number per age group of the film (under 30 days, 180 days, 1 year,
  3 years, older).
- **Loss.** For each liked rating at time t, softmax cross-entropy over the films the user could
  have picked:

$$L = -\log \frac{e^{s_{ui}}}{\sum_{k \in C} e^{s_{uk}}}$$

  $C$ holds the liked film and every film released by t that the user never rated. The liked film is
  removed from the history, and only ratings given before t are used.
- **Early stopping** watches the loss on 5% of the users, kept out of the updates.

## 5. Hybrid

1. **Normalize.** Each component's scores become z-scores per user. Mean and deviation come from
   films that have ratings, so an unreleased film cannot shift them.
2. **Calibrate.** $P = \sigma(a z + b)$ (Platt scaling) maps z to the probability that the user
   likes the film. Each component has its own curve; content has a second one for new films.
3. **Blend.**

$$P_{ui} = t_i\,[\alpha P_{CF} + (1-\alpha) P_{content}] + (1-t_i)\,P_{content}^{new}$$

$$P_{CF} = w_u P_{MF} + (1-w_u) P_{bias}, \qquad t_i = \frac{n_i}{n_i + c_i}, \qquad w_u = \frac{n_u}{n_u + c_u}$$

$n_i$ and $n_u$ are rating counts; $t_i = 0$ for a film with no ratings.

- **Fixed:** α = 0.8, $c_i = c_u = 0$, so the weights do not depend on the counts.
- **Adaptive:** α = 0.8, $c_u = 20$, $c_i = 0$. The search could choose a gradual hand-over from
  content to CF ($c_i > 0$) and did not.
- **Fallbacks:** popularity replaces content for a user with no liked film; the bias baseline
  replaces CF for a user with no history.

**Tuning window** (also used to choose the Two-Tower). Calibration and weights were fitted on July
2018 to June 2019, with monthly refits, inside the training data. Validation played no part in it,
and the settings were not changed after the validation results were seen.

### Gated hybrid (experiment)

$$P_{ui} = (1-g_{ui})\,P^{hybrid}_{ui} + g_{ui}\,P^{TT}_{ui}, \qquad g_{ui} = g_{max}\; t(n_u, c_u)\; t(n_i, c_i)$$

$$t(n, c) = 0 \text{ if } n = 0, \text{ otherwise } \frac{n}{n+c}$$

- **c = 0** switches a count off: t = 1 for every n > 0. The case 0/0 never occurs, and t(0, 0) = 0
  is the limit of n/(n+c) at n = 0.
- **A film or a user with no ratings** has g = 0 for any c, so the fixed hybrid decides alone.
- **g_max = 0** is exactly the fixed hybrid.
- $P^{TT}$ is the Two-Tower's score after the same per-user z-score and Platt curve as in step 1-2.

**Protocol.** The grid (37 gates), the selection rule and the acceptance criteria are in
`configs/experiments/gated_hybrid.yaml` and were written before the first run. Four stages follow
in time order, each only if the one before passed: A (2017-07 to 2018-06) fits the curve and chooses
the gate; B (2018-07 to 2019-06) confirms it unchanged; C (2019-07 to 2021-06) checks for losses on
established films; then one validation run. A, B and C are inside the training data.

**Confidence intervals.** 95% percentile bootstrap, 10,000 resamples of whole users, on the paired
difference of the two models. All requests of a drawn user are taken together. For recall the
statistic is (hits of a - hits of b) / liked films.

## 6. Selection and test policy

- Search grids were fixed before running. When settings are within one standard error, the simpler
  one is chosen.
- More than 110 settings of the single models were scored on validation, so their validation
  scores are optimistic.
- The test set was scored once, after all models were chosen ([results](FINAL_RESULTS.md)). No test number changes a
  setting. Metrics, comparisons, success criteria and statistics were fixed in advance:
  [FINAL_EVALUATION.md](FINAL_EVALUATION.md).

## 7. Limitations

- A rating is a proxy for watching: people choose what to rate, often long after release.
- In the rolling scenario new releases are over-represented, because people rate what they have
  just watched.
- The catalog is small and dense (60-67 candidate films). Conclusions may not carry over to large,
  sparse catalogs.
- The calibration for new films rests on six releases.
- The MF regularization λ = 0.1 is at the edge of the range searched.

## 8. Reproducibility

Settings and seeds are in `configs/`; the reported numbers of the MF experiments are in
`reports/reference/`. After preparing the data (see [DATA.md](DATA.md)):

```bash
uv sync
uv run python scripts/run_experiments.py mf_search         # 24 fits
uv run python scripts/run_experiments.py torch_mf          # 11 fits
uv run python scripts/run_experiments.py mf_learning_rate  # 3 fits, training loss only
uv run python scripts/tune_hybrid.py                       # calibration and weights
uv run python scripts/evaluate.py                          # T0 and T1
uv run python scripts/evaluate.py --ablation               # ablation on T0 and T1
uv run python scripts/evaluate_rolling.py                  # rolling evaluation and ablation
uv run python scripts/tune_two_tower.py                    # Two-Tower steps, tuning window
uv run python scripts/run_experiments.py two_tower         # Two-Tower steps, validation, 3 seeds
uv run python scripts/evaluate_picks.py                    # users with only 1, 3 or 5 picks
uv run python scripts/evaluate_gate.py                     # gated hybrid, stops where it fails
uv run python scripts/plot_gate.py                         # its figures
uv run python scripts/export_model.py                      # model file for serving
```

`tune_two_tower.py` also prints the fixed hybrid's score, so it needs `tune_hybrid.py` first. All of
these use validation or earlier data. Only
`final_evaluation.py --run-test-once` scores the test set.

Repeating all 38 MF runs on the same machine gave the same epochs and the same NDCG@5 for the 35
search runs, and the same training loss (to the reported digits) for the 3 learning-rate runs.
Another machine or library version may differ in the last digits.

Heavy scripts run one job at a time on at most 2 cores with a time limit, stop under memory
pressure, and save every finished job.
