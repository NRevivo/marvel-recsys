# The API

A FastAPI server over the inference module of [SERVING.md](SERVING.md). It adds validation, titles and
a page layout. The model and its scores are unchanged: every page in the check below has exactly the
ranks and scores of the inference module.

```bash
# once: the model and the title catalog, see SETUP.md
uv run uvicorn recsys.api.app:app                 # http://127.0.0.1:8000/docs
```

## Endpoints

| Endpoint | Returns |
|---|---|
| `POST /api/v1/recommendations/from-picks` | The "For you" page: a hero and up to four shelves |
| `GET /api/v1/catalog` | All 117 titles that the app shows, most-voted first |
| `GET /api/v1/movies/search?q=&kind=&limit=` | Search by title; no match is an empty list |
| `GET /api/v1/heroes` | 119 characters with the titles they lead or have a major role in |
| `GET /api/v1/titles/{id}` | For the page of one title: its main characters and up to 6 related titles |
| `GET /artwork/{posters,backdrops,portraits}/{id}.jpg` | The images behind `posterUrl`, `backdropUrl` and `portraitUrl` |
| `GET /health` | Model version, training cutoff and catalog size |

All ids are IMDb ids. The server keeps no visitors and no sessions: the picks come with every request.
The model and catalog are loaded once at startup. If a file is missing, damaged, or the catalog and
the model have different titles, the server does not start.

The model knows one more title, Big Hero 6, which the app does not show (`hidden_titles` in
`src/recsys/api/app.py`). It is never returned, and as a pick it is an unknown title. It stays in the
training data and in every reported result, so no result had to be computed again.

**Related titles are not recommendations.** They are the same for every visitor and are computed when the
catalog is exported (`features/related`): 80% shared characters, 20% style and genres, titles that share a
character first. These weights are a judgment and were not measured, because ratings say who liked
what, not which films belong together. `basis: "style"` means that no other title shares a character with this
one; the app then calls the shelf "Similar in style". The model and its scores are not involved.

## The page

Request: `picks` (up to 118, may be empty; accuracy was measured with 1, 3 and 5), `hidden` ("not for me", never returned, does not change the
scores) and `shelfSize` (1-10, default 5).

| Place | Section | Titles | Order |
|---|---|---|---|
| 1 | `hero` (Your next watch) | One title, see below | Hybrid |
| 2 | `because_you_liked` | Rated, share a character with a pick | Hybrid |
| 3 | `explore` (Movies & series) | No ratings, share a character with a pick | Content similarity |
| 4 | `fan_favorites` | The top of the hybrid ranking | Hybrid |
| 5 | `something_different` | Rated, share no character with any pick | Hybrid |

**No title appears twice.** Titles are given out in a fixed order: hero, `fan_favorites`,
`because_you_liked`, `something_different`, `explore`. Fan favorites goes before the filtered shelves
so that it stays the top of the validated ranking, minus the hero. One result: a title that shares a
character with a pick can be in `fan_favorites` rather than in `because_you_liked`.

**Two orders, both in the response.** `hybridRank` is the place in the model's own ranking and
`position` is the place on the shelf. `hybridRank` is null for titles without ratings.

**Hero, first rule that finds a title** (`heroStrategy` says which one was used):

1. `related_to_picks`: with 3 picks or more, the best hybrid title that shares a character with a pick.
2. `top_ranked`: the best hybrid title. Used with fewer picks, where rule 1 was less accurate.
3. `similar_unrated`: every rated title is picked or hidden; the most similar title without ratings.
4. `none`: nothing is left, `hero` is null.

**Empty shelves.** A shelf with fewer than 3 titles (or fewer than `shelfSize`, if that is smaller) is
left out and listed in `hiddenSections` with `no_picks` or `too_few_titles`. No shelf is filled with
titles that break its promise.

| Shown to the 584 simulated visitors | 1 pick | 3 picks | 5 picks |
|---|---|---|---|
| `because_you_liked` | 71% | 99% | 100% |
| `explore` | 75% | 99% | 100% |
| `fan_favorites`, `something_different` | 100% | 100% | 100% |

## Explanations

The API returns facts; the frontend writes the sentence.

```json
{
  "film": {"id": "tt3315342", "title": "Logan", "year": 2017, "...": "..."},
  "position": 1,
  "hybridRank": 2,
  "score": {
    "value": 0.2235,
    "type": "liked_probability",
    "parts": {"mf": 0.1835, "content": 0.04}
  },
  "explanation": {
    "reasonType": "shared_characters",
    "scoringStrategy": "hybrid",
    "sourceIds": ["tt1877832", "tt0290334", "tt1270798"],
    "sharedCharacters": [
      {"id": "logan", "name": "Logan", "sourceIds": ["tt0290334", "tt1877832", "tt1270798"]}
    ]
  }
}
```

(Numbers rounded and the second shared character left out here.)

- `reasonType`: why the title is in this place: `shared_characters`, `fan_favorite` or
  `different_from_picks`.
- `scoringStrategy`: what ordered it: `hybrid`; `bias_content` (no pick has ratings); `bias` (no picks);
  `content_similarity` (the title has no ratings).
- `sourceIds`: the picks that share a character with it, strongest link first.
- `sharedCharacters`: up to 3, strongest first. Strength is the character's part of the content
  similarity.
- `score.type`: probabilities and similarities must not be compared or mixed in one list.

## Errors

Every error has the same body. Codes: `validation_error` (422), `unknown_title` (422), `not_found`
(404), `method_not_allowed` (405), `http_error` (any other HTTP error), `internal_error` (500, no
internals shown).

```json
{"error": {"code": "unknown_title", "message": "Some titles are not in the catalog",
           "details": [{"field": null, "message": "tt9999999"}]}}
```

## Speed

`scripts/benchmark_api.py`: one uvicorn worker on an Apple Silicon Mac, the client on the same
computer, 5,000 requests each, whole answer read. A deployed server adds the network and a slower CPU.

| Request | Clients | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|---|
| Recommendations, 3 picks | 1 | 0.67 | 0.75 | 0.85 |
| Recommendations, 5 picks | 1 | 0.70 | 0.78 | 0.89 |
| Recommendations, 3 picks | 8 | 3.88 | 7.79 | 7.93 |
| Search | 1 | 0.19 | 0.21 | 0.23 |
| Catalog | 1 | 0.29 | 0.36 | 0.37 |
| Characters | 1 | 0.42 | 0.45 | 0.48 |

With 8 clients the requests wait for each other: about 1,800 pages per second in total. The
server answers 0.6 seconds after it starts and uses 84 MB. A page is about
20 KB.

## The React app

- The TypeScript types are generated from this API. After a change in the schemas or routes, run
  `uv run python scripts/export_openapi.py` and `npm run api:types` in `frontend/`; a test fails until then.
- `/catalog` is the app's only source of titles. `usesTmdb` tells it whether to show the TMDB credit.
- A title without artwork has no `posterUrl` key, as the optional type expects.
- The app asks for `shelfSize` 6. The first title of `because_you_liked` becomes the "Top pick".
- Only Favorites are sent as `picks`. Watched, Watchlist and Not interested are sent as `hidden`: they take
  titles off the page and do not change the scores. After an action the title leaves at once and the page is
  asked for again in the background.
- `frontend/src/data/reasons.ts` turns the explanation into text. It says only what the facts say.
- CORS is off unless `RECSYS_CORS_ORIGINS` lists the app's address. In development Vite forwards `/api` and
  `/artwork` (`frontend/vite.config.ts`); for production see [DOCKER.md](DOCKER.md#before-deploying-nothing-is-deployed-yet).

## Limits

- **Age ratings.** The catalog has none. A visitor who picks family animation still gets Deadpool in
  `fan_favorites`. Do not present the app as safe for children. Future work.
- **Personalization.** With a few picks the hybrid ranking is similar for everyone
  ([PERSONALIZATION.md](PERSONALIZATION.md)). The page shows more of the personal signal but does not
  create more of it, and its gain was measured on the users it was designed on.
- **One shared character is enough to be "related".** Civil War includes Spider-Man, so a spy-film
  visitor gets Into the Spider-Verse as the hero. The reason is true but can feel weak.
- **Titles without ratings.** `explore` is ordered by shared characters only. MovieLens has no ratings
  for series and the newest films, so the quality of this shelf is unknown. Some are not released yet.
- **"Not for me"** only removes titles. It does not teach the model.
- No rate limits and no login; both belong to deployment.
