# Why the recommendations look alike

The served hybrid is accurate, but visitors with different picks get nearly the same list. This page
measures that, looks for the cause, and proposes a page layout that shows more of the personal signal
without changing the model.

**Validation only; the test set was not used.** Nothing was tuned and the production model is
unchanged. The visitors are the 584 simulated ones of [RESULTS.md](RESULTS.md#a-user-with-only-a-few-picks),
on a model trained without them. Every ranking uses the same 60 candidate films and hides only the
visitor's own picks. All numbers are in `reports/reference/personalization.json`.

## Short answer

1. **The film bias dominates.** How well a film is rated by everyone varies by 0.50 stars between
   films. The taste term varies by 0.04-0.07 stars after 1-5 picks.
2. **Because the taste signal from a few picks is very weak.** With the same visitors' real history
   (median 24 ratings) it is 0.17 stars, and the lists become both more personal and more accurate.
3. **Calibration adds to it.** It shrinks content's effective share from 20% to 8-11%.
4. **Catalog size is not the cause.** Content gives very different lists from the same 60 films.

Removing the film bias is not a fix: NDCG@5 falls from 0.523 to 0.182, close to random (0.145).

## The three models

Top 5, 95% bootstrap intervals over visitors. Jaccard distance: 0 = same list for everyone, 1 = nothing
shared. Diversity: 1 − cosine between the films of one list. Novelty: −log2 of the share of training
users who rated the film; higher = less known.

| Picks | Model | NDCG@5 | Jaccard distance | Diversity | Novelty (bits) | Films shown (of 60) | Gini |
|---|---|---|---|---|---|---|---|
| 1 | Fixed hybrid | 0.521 | 0.395 [0.382, 0.409] | 0.812 | 1.86 | 16 | 0.89 |
| 1 | Bias baseline | 0.515 | 0.121 [0.104, 0.137] | 0.763 | 1.96 | 6 | 0.91 |
| 1 | Content | 0.299 | 0.859 [0.851, 0.866] | 0.481 | 1.95 | 49 | 0.59 |
| 3 | Fixed hybrid | 0.523 | 0.493 [0.478, 0.508] | 0.825 | 1.81 | 19 | 0.88 |
| 3 | Bias baseline | 0.515 | 0.305 [0.285, 0.323] | 0.805 | 1.94 | 8 | 0.90 |
| 3 | Content | 0.295 | 0.875 [0.868, 0.880] | 0.496 | 2.07 | 49 | 0.58 |
| 5 | Fixed hybrid | 0.529 | 0.558 [0.544, 0.569] | 0.830 | 1.74 | 17 | 0.87 |
| 5 | Bias baseline | 0.515 | 0.424 [0.404, 0.443] | 0.831 | 1.90 | 10 | 0.89 |
| 5 | Content | 0.325 | 0.855 [0.846, 0.863] | 0.480 | 2.07 | 50 | 0.62 |

- **Much of the hybrid's distance is not personalization.** The bias baseline ranks the same for
  everyone, yet its distance grows from 0.12 to 0.42, only because each visitor's own picks are hidden.
  The hybrid's lead over it *shrinks* with more picks: 0.27, 0.19, 0.13. At every number of picks it
  shares 78-79% of its top 5 with the bias baseline.
- **The hybrid shows better-known films than the bias baseline** (lower novelty), and content repeats
  the same characters inside a list (lower diversity).
- With 1 pick, 15% of content's slots are films that share no character with it. They tie at
  similarity 0 and are filled in catalog order.

![Share of visitors shown each film](../reports/figures/personalization_exposure.png)

With 3 picks, four films reach 77-88% of the visitors, and the first title is the same for 86%.

## Where it comes from

One ingredient changed at a time, all from the same frozen parameters. These are measuring tools, not
candidate models. 3 picks; the pattern is the same for 1 and 5.

| Ranking | Jaccard distance | Top 5 shared with bias | NDCG@5 | Against the hybrid (± SE) |
|---|---|---|---|---|
| **Fixed hybrid (served)** | 0.493 | 79% | 0.523 | |
| MF alone, no content | 0.471 | 80% | 0.519 | -0.004 ± 0.004 |
| Hybrid without calibration (z-scores averaged) | 0.633 | 63% | 0.521 | -0.002 ± 0.007 |
| Hybrid without the film bias | 0.926 | 10% | 0.182 | -0.341 ± 0.016 |
| Taste term of MF alone | 0.927 | 10% | 0.173 | -0.351 ± 0.017 |
| MF with the visitor's real full history | 0.679 | 63% | 0.543 | +0.020 ± 0.008 |
| Random | 0.952 | 9% | 0.145 | -0.378 ± 0.017 |

![Personalization against accuracy](../reports/figures/personalization_causes.png)

**Bias dominance: the direct cause.** MF predicts stars as film bias + taste. The first varies by 0.50
stars and the second by 0.06 (3 picks), so taste can only swap films that were already close. It is also
why the list is accurate: people mostly like the films everyone likes.

**Weak collaborative signal: the root cause.** A pick says "5 stars", on average 1.31 stars above what
the model expects for that film. With 3 picks the fold-in explains 1.22 of them by "this visitor rates
generously", which moves every film equally, and 0.06 by taste. That is a sensible reading of three
high ratings and no low ones. The taste term also gets *worse* as a ranking with more picks: NDCG@5
0.220, 0.173, 0.118 for 1, 3 and 5 (random: 0.147, 0.145, 0.125).

**Calibration: a secondary cause.** The curves are steeper for MF than for content, so content's
nominal 20% is 8-11% of the variation in the final score. Without calibration the lists are more
personal; accuracy is unchanged with 3 and 5 picks and lower with 1 (-0.012 ± 0.006). This is a lead,
not a result: these users cannot be used to choose it. It would need its own experiment on the
tuning window.

**Catalog size: no.** Random lists from the same films have distance 0.952 and content 0.875. What is
small is the group of films that nearly everyone likes.

## Eight visitors

The picks were written before their lists were seen (`configs/experiments/personalization.yaml`).
Production model, first three picks, hybrid top 5:

| Visitor | Picks | Top 5 |
|---|---|---|
| Cosmic comedy | Guardians, Ragnarok, Guardians 2 | Into the Spider-Verse, Infinity War, Endgame, Deadpool, Logan |
| Dark and violent | Logan, The Punisher (2004), Blade | Into the Spider-Verse, Deadpool, Infinity War, Guardians, Iron Man |
| Spider-Man fan | Spider-Man 2, Homecoming, Spider-Man | Into the Spider-Verse, No Way Home, Infinity War, Guardians, Logan |
| X-Men fan | X2, Days of Future Past, First Class | Into the Spider-Verse, Logan, Infinity War, Guardians, Endgame |
| Spy thriller | Winter Soldier, Civil War, Black Widow | Into the Spider-Verse, Endgame, Infinity War, No Way Home, Guardians |
| Family animation | Big Hero 6, Into the Spider-Verse, Ant-Man and the Wasp | Endgame, Guardians, Infinity War, **Deadpool**, Ragnarok |
| Magic, mixed | Doctor Strange, WandaVision, Loki | Into the Spider-Verse, Infinity War, Guardians, Endgame, No Way Home |
| Street series only | Daredevil, Jessica Jones, The Punisher (series) | Into the Spider-Verse, Infinity War, Guardians, Endgame, Ragnarok |

The street-series visitor gets exactly the list of someone who picked nothing. The family visitor gets
Deadpool: the model knows nothing about age ratings, and the catalog has none.

## Proposal: several shelves, same model

Approved and built in the API with small changes; [API.md](API.md#the-page) has the final rules. The
hero is taken out before the hybrid's list is filled, so that list is the top of the ranking without
the hero, and a shelf with fewer than 3 titles is hidden. The measurements below are of the prototype.

The hybrid stays as it is, as one shelf among several. The others use rules, not weights: each one
filters titles and keeps an order that already exists. A title appears once, and the hybrid's list is
filled first, so it is always exactly the validated one.

| Position | Shelf | Which titles | Order |
|---|---|---|---|
| 1 | Hero | The first title of the hybrid's ranking that shares a character with a pick | Hybrid |
| 2 | Because you picked … | Rated titles that share a character with a pick | Hybrid |
| 3 | New films and series for you | Titles without ratings that share a character with a pick | Content similarity |
| 4 | Loved by Marvel fans | The hybrid's top 5, unchanged | Hybrid |
| 5 | Something different | Rated titles that share no character with any pick | Hybrid |

For the X-Men fan, shelf 2 is X-Men, The Last Stand, Apocalypse, Dark Phoenix, Doctor Strange 2, and
shelf 3 is X-Men '97, Doomsday, Deadpool & Wolverine, Legion, Brand New Day.

Measured on the same visitors:

| | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| Jaccard distance: hybrid top 5 | 0.40 | 0.49 | 0.56 |
| "Because you picked" | 0.80 | 0.79 | 0.79 |
| "New films and series" | 0.76 | 0.79 | 0.76 |
| "Something different" | 0.53 | 0.68 | 0.72 |
| Whole page, up to 20 titles | 0.54 | 0.56 | 0.58 |
| Control: 20 titles of the hybrid alone | 0.21 | 0.32 | 0.40 |
| Same first title for the largest group: hybrid / proposed hero | 87% / 23% | 86% / 47% | 81% / 58% |
| Visitor later liked the first title: hybrid / proposed hero | 0.377 / 0.298 | 0.375 / 0.387 | 0.375 / 0.408 |

- **The hero costs no measurable accuracy from 3 picks on** (+0.012 ± 0.019; 5 picks +0.033 ± 0.017).
  With 1 pick it does (-0.079 ± 0.021). The app already asks for at least 3.
- **Order "Because you picked" by the hybrid, not by similarity:** NDCG@5 of the shelf's titles is
  0.419 against 0.266 (3 picks). The price is that the top titles are often team films: the Spider-Man
  fan sees Endgame and Iron Man there. The reason line must name the shared character.
- **Rejected: a shelf ranked by the taste term** ("your taste only"). From 3 picks on it is close to random.
- **"Loved by Marvel fans" is an honest name.** Calling this shelf "Picked for you" would not be.

## Limits

- Jaccard measures difference, not satisfaction. Whether the page *feels* personal needs real users.
- "New films and series" cannot be scored: MovieLens has no ratings for those titles.
- The simulated picks are random liked films of experienced users.
- The page was designed after looking at these users. The hero's gain is a description, not a
  confirmed result.

## Reproduce

```bash
uv run python scripts/check_serving_parity.py          # once: fits the model used here
uv run python scripts/evaluate_personalization.py      # 10 seconds
uv run python scripts/plot_personalization.py
```
