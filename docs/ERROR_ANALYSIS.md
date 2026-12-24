# Error analysis

Where the fixed hybrid, the model the app serves, is right and wrong. **All numbers are validation results**
(July 2021 to June 2022, 771 users, 60 films, T0 unless stated). The test set was not used, no model was fitted
and no setting was changed: this explains the frozen model.

**In short**

1. Users with more ratings get better lists: NDCG@5 goes from 0.46 (5-9 ratings) to 0.75 (40 or more). Part of the rise is that fewer films are left.
2. How diverse a user's taste is makes no visible difference.
3. The hybrid's choices go with a high *average* rating more than with *many* ratings. Popularity bias is weaker than that, but
   it is there: rarely rated films are found least often.
4. It gives too little room to films over 11 years old: it finds 24% of their likes, against 67% for recent films.
5. Its largest weakness is new films: 72% of the recommendations in T1, against 40% of the likes.

**How to read it.** This is an observation of one frozen model on one year. It shows what goes together, not what causes what: no
experiment changed one thing and kept the rest. Possible reasons are marked as such. Groups and films were looked at after
the fact, many at a time, so single differences are ideas to test and not findings with a p-value.

Also, 64% of the recommended films were not rated in the window at all, 27% were
liked and 9% got a lower rating. "Not rated" may mean "not watched", so a miss is not always a mistake.

## Users

![NDCG@5 by history length and by taste diversity](../reports/figures/errors_users.png)

**History length.** A user with 45 of 60 films rated has 15 left, so any list looks good. The dashed line shows this:
the expected score of a random order. The gain over random still grows, from 0.37 to 0.49, so the shorter list of
candidates is not the whole explanation. Users who rate a lot may also differ in other ways. The advantage over popularity shrinks, from 0.20 to 0.08.

**Taste diversity** is the average content distance (characters, style, genre) between the films a user liked. Diverse
users also have other history lengths, so the groups are compared at equal history. The scores are 0.54, 0.52 and 0.54,
with intervals of about ±0.05. Most Marvel users like varied films, so this measure separates them only weakly.

22% of the users got no liked film in their five.

## Films

![Films recommended more, or less, than they were liked](../reports/figures/errors_films.png)

**Over-recommended.** *Big Hero 6* was recommended to 238 users and 22 liked it in the window; *X-Men: Days of Future Past* to 141,
and 12 liked it. Both have high averages. "Over-recommended" compares with the likes of
this one year; it does not say that the users would dislike the film.

**Missed.** *Spider-Man* (2002) and *Spider-Man 2*: 32 of 127 likes found. *Spider-Man 3* got 20 likes and was found for nobody. A possible
reason is *No Way Home* (December 2021), which brings back the older Spider-Men. The five older films got 5% of all likes in the
three years before the window, 8% from July to November 2021 and **19% in December 2021**. The model has no input that says
"this film is relevant this month". The timing fits, but it does not prove the cause.

![Recommendations and likes by popularity and by age](../reports/figures/errors_film_groups.png)

**Age.** Films over 11 years old are 45% of the available films, 18% of the likes and 11% of the recommendations. Recall falls
from 0.67 (under 3 years) to 0.24 (95% interval 0.20 to 0.29).

**Popularity.** The 14 least rated films have the lowest recall, 0.14 (0.09 to 0.21). The most rated films get slightly *less* room
than their likes, 23% against 26%.

## Popularity bias

![Recommendation rate against rating count and average rating](../reports/figures/errors_popularity_bias.png)

**There is popularity bias, and it is not the strongest pattern.** Films with more ratings are recommended more often (rank correlation 0.57),
and the least rated films have the lowest recall. The average rating goes together with the recommendations much more closely: 0.95. *X-Men* (2000) has over 21,000 ratings and is recommended to 12% of the users who
had not rated it; *Into the Spider-Verse*, with 6,000, to 97%.

The two cannot be fully separated here: films with more ratings also have higher averages (0.63). And the average is itself a kind of
popularity, the taste of the majority, so users with unusual taste may be served less well. This was not measured.

Possible sources, from how the model is built and what the lists show:

- **The film bias in matrix factorization.** It adds the same amount for every user. On average 3.9 of the 5 films are the same as in
  the bias baseline, which has no personal taste. The personal part mostly decides the rest and the order.
- **The likes have the same pattern.** Films with a high average are also liked more often (correlation 0.95), so following it pays off
  in NDCG. The likes are not neutral either: people rate what they have watched, and they watch what is well known.
- **It is exaggerated by the list.** A small lead in score becomes a place in every list: the ten most recommended films take 61% of the
  places and 40% of the likes.

Still, the 771 users get 754 different lists, counting order.

## Hybrid against ALS

| | |
|---|---|
| Same NDCG@5 | 597 of 771 users |
| Hybrid better | 106 users, by 0.148 on average |
| ALS better | 68 users, by 0.157 on average |
| Of these, same liked films in another order | 66 of the 106, and 40 of the 68 |
| Films exchanged | 281 of 3,851 places (7%) |
| Hits among films the hybrid added | 46 |
| Hits among films it dropped | 34 |

The gain of 0.0065 on known films is the balance of small changes in both directions. **When ALS wins it is mostly by order:** both
lists hold the same liked films and ALS puts one higher. In the other 28 cases the hybrid lost one liked film. No single film
explains these losses. By history length the interval excludes zero only at 20-29 ratings (+0.023); with five groups, one such result can be chance.

The content part does make one visible mistake. *Captain America* (1990) has an average rating of 2.0, but its content is very close to
*The First Avenger* (cosine 0.81). The hybrid added it for 22 users and none of them liked it. In the other direction it dropped *Big Hero 6*
for 30 users, and none of them liked it either.

## New films (T1)

![Recommendations and likes of new films](../reports/figures/errors_new_films.png)

The hybrid finds 97% of the likes of *No Way Home*, which is 39% of all its hits in T1 (651 of 1,674). But without ratings it
cannot tell a success from a failure: *Black Widow* is recommended to 92% of the users and liked by 15%. *Eternals* shows the other
side: its characters appear in no earlier film, its content similarity to every one of them is 0, and 2 of 73 likes are found.

Part of this is the setup. T1 ranks films before their release, and *Multiverse of Madness* came out two months before the end of the window, so few
people could rate it.

## Three users

Chosen by a rule, not by eye, among 95 users with 10-30 ratings and 3-6 later likes.

| | Best against popularity | No hit, most likes missed | Best for ALS against the hybrid |
|---|---|---|---|
| **Ratings** | 19 | 25 | 18 |
| **Among the favorites** | Thor: Ragnarok, Guardians of the Galaxy | Far From Home, Endgame, Captain Marvel | Endgame, Black Panther, Civil War |
| **Recommended** | **Endgame**, **Homecoming**, **Far From Home**, Into the Spider-Verse, Civil War | Deadpool, Logan, Deadpool 2, X-Men: First Class, Days of Future Past | **Age of Ultron**, **Iron Man**, Far From Home, Doctor Strange, Iron Man 2 |
| **Liked later** | Endgame, Homecoming, Far From Home | Spider-Man 1-3, The Amazing Spider-Man 1-2, Venom | Iron Man, Age of Ultron, Captain Marvel |
| **NDCG@5** | 1.00 (popularity 0.00) | 0.00 (popularity 0.30) | 0.77 (ALS 0.95) |

Bold: liked later. The second user is the Spider-Man pattern in one person. For the third, ALS had *Captain Marvel* where the hybrid put *Iron Man 2*.

## Limits

- One year, 771 users and 60 films, and only one release like *No Way Home*. Another year can look different.
- Validation was also used to choose the settings, so the scores are optimistic.
- Only users with at least 5 Marvel ratings on MovieLens. New visitors of the app are not covered.
- Unrated films count as misses, although nobody knows whether the user would have liked them.

## What this means

- The frozen model stays as it is. Changing it after seeing these errors would mean tuning on validation once more.
- Ideas for a later version, not tested: a time signal for sudden interest, a limit on how many new films one list holds,
  and a film quality estimate for films without ratings.
- For the final test: the T1 score will depend strongly on which new films came out. It has only five.

## Reproduce

```bash
uv run python scripts/final_evaluation.py --rehearsal   # 10 minutes: saves the lists
uv run python scripts/analyze_errors.py                 # seconds
uv run python scripts/plot_errors.py
```

Numbers: [error_analysis.json](../reports/reference/error_analysis.json).
