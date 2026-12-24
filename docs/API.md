# The API

A FastAPI server over the inference module of [SERVING.md](SERVING.md). It adds validation, titles and
a page layout. The model and its scores are unchanged: every page in the check below has exactly the
ranks and scores of the inference module.

```bash
uv run python scripts/export_app_catalog.py       # once: titles, runtimes and artwork paths
uv run python scripts/export_model.py             # once: the model (see SERVING.md)
uv run uvicorn recsys.api.app:app                 # http://127.0.0.1:8000/docs
```

## Endpoints

| Endpoint | Returns |
|---|---|
| `POST /api/v1/recommendations/from-picks` | The "For you" page: a hero and up to four shelves |
| `GET /api/v1/catalog` | All 118 titles, most-voted first |
| `GET /api/v1/movies/search?q=&kind=&limit=` | Search by title; no match is an empty list |
| `GET /api/v1/heroes` | 121 characters with the titles they lead or have a major role in |
| `GET /artwork/{posters,backdrops}/{id}.jpg` | The images behind `posterUrl` and `backdropUrl` |
| `GET /health` | Model version, training cutoff and catalog size |

All ids are IMDb ids. The server keeps no visitors and no sessions: the picks come with every request.
The model and catalog are loaded once at startup. If a file is missing, damaged, or the catalog and
the model have different titles, the server does not start.

## The page

Request: `picks` (up to 50, may be empty), `hidden` ("not for me", never returned, does not change the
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
| Recommendations, 3 picks | 1 | 0.68 | 0.77 | 0.91 |
| Recommendations, 5 picks | 1 | 0.71 | 0.79 | 0.90 |
| Recommendations, 3 picks | 8 | 3.95 | 7.94 | 8.21 |
| Search | 1 | 0.20 | 0.22 | 0.25 |
| Catalog | 1 | 0.32 | 0.37 | 0.38 |
| Characters | 1 | 0.43 | 0.46 | 0.50 |

With 8 clients the requests wait for each other: about 1,700 pages per second in total. The
server answers 0.6 seconds after it starts and uses 82 MB. A page is about
20 KB.

## The React app

- `film` has the fields of `Film` in `frontend/src/types.ts`; a test compares the two. A title without
  artwork has no `posterUrl` key, as the optional type expects.
- The page has more shelves than today's `ForYouFeed` type, so that type changes when the app is
  connected. `hero` fills both `hero` and `topPick`.
- CORS is off. In development, proxy `/api` and `/artwork` through Vite; in production, serve the app
  and the API from one address.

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
