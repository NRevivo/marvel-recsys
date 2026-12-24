# What each model taught

A short note per model: what it does, what went wrong and what the numbers say. **All numbers here are validation
results**, from before the final test. The test is in [FINAL_RESULTS.md](FINAL_RESULTS.md), all validation tables are in
[RESULTS.md](RESULTS.md) and the formulas in [METHODOLOGY.md](METHODOLOGY.md#4-models).

T0 ranks only films released before the cutoff. T1 also has films released during the window.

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
[docs/RESULTS.md](RESULTS.md#gated-hybrid-rejected).

**Star ratings (not in the model):** real stars make the lists more personal at the same accuracy, and
more accurate only with many ratings. The served model still uses favorites only. Details in
[docs/RATINGS.md](RATINGS.md). Using them only from 10 or 20 ratings on, or blending them in
gradually, did not pass either: [docs/RATING_SWITCH.md](RATING_SWITCH.md).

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
