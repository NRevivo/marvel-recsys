# Frontend

Mobile-first React app for the Marvel recommender. React + Vite + TypeScript + Tailwind v4.

```bash
npm ci
npm run dev        # http://localhost:5173, needs the API (below)
npm run build      # typecheck + production build; needs no API and no data
npm test
```

The titles come from the API. Start it first with `docker compose up` in the main folder
([docs/SETUP.md](../docs/SETUP.md)). Vite forwards `/api` and `/artwork` to `http://127.0.0.1:8000`;
`API_URL` changes that address.

Preview a For you state (the catalog still comes from the API): `?state=loading`, `?state=error`, `?state=empty`, `?state=ready`.

## Addresses

| Address | Screen |
|---|---|
| `/` | For you |
| `/explore?q=&kind=&genre=&show=unwatched&sort=` | Explore and search; everything chosen lives in the address |
| `/library/watchlist`, `watched`, `favorites`, `not-interested` | My library: `?q=&kind=&show=unrated&sort=`. Sort: `newest`, `oldest`, `title`, `rating-high`, `rating-low` |
| `/title/:id` | One title, by IMDb id |
| `/profile` | Counts, preferences, data credits, clear the library |
| `/favorites/edit`, `/watched/edit` | Mark many titles at once |
| `/welcome` | First visit |

In production the server must answer every one of these with `index.html` ([docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md)).

## The library

A title has one mark or none: `watchlist`, `watched`, `favorite` or `notInterested`. One mark means two
collections can never contradict each other. A favorite is a watched title that you love, so the Watched
list also shows favorites.

| Action | Result |
|---|---|
| Add to Favorites | favorite, so also watched; leaves the Watchlist |
| Mark as watched | watched; leaves the Watchlist |
| Remove from Favorites | watched |
| Not interested | leaves every other collection; not offered for a watched title |
| Rate, 0.5 to 5 | also watched; a favorite stays a favorite |
| Clear rating | stays in its collection |
| Remove from Watched | the rating goes too; Undo brings both back |

A rating and a favorite are two answers. Neither is ever made from the other, and only favorites reach
the recommendations. Ratings are collected and shown, but the engine does not use them.

Every action returns the earlier entries, and Undo puts exactly those back. The library is saved in
`localStorage` under `library-v2`. Older data (`library`, and before it `picks`, `liked` and `dismissed`) is moved
once, without ratings, and deleted only after the new entry was read back. Version 2 has its own key because a tab
that still runs version 1 would save over the ratings.

## Title controls

Every screen uses the same controls from `components/title/`, and all of them take their words, icons and
actions from `data/titleActions.ts`. A screen never defines a library action of its own.

| Control | Where | What it shows |
|---|---|---|
| `TitleBar` | main recommendation, title page | next step, the other moves, stars, heart |
| `TitleCard` | every grid and shelf | poster, name, one line (your stars once rated), one `TitleButton` |
| `HoverActions` | on a poster, only while a mouse is on it | shortcuts: Watchlist, Watched, Favorite, or the stars of a watched title. Everything in it is also in the quick panel, for touch and the keyboard |
| `TitleGrid`, `ListTools` | My library, Explore | the one grid, with search, filters, order and a line of facts |
| `TitleButton` | cards and lists | the title's state; opens the quick panel |
| `LeadButton` | lists, Watchlist banner, top pick | only the next step, e.g. Mark as watched |
| `QuickPanel` | one for the whole app | stars, the four switches, Details, Undo. Next to the button on a wide screen, a sheet on a phone |

- On touch screens, Watchlist and Not interested cards show their next step as a button, because there is no hover.
- Order and filters go by the ratings from when they were chosen, so a title does not jump away from the hand that rates it.
- An answered recommendation stays on screen with its new state. "Next pick" (or "Update my picks" after an answer on a shelf) lets the new page in. Removing a favorite that the page was built on lets it in at once.
- Icons: bookmark = Watchlist, check = Watched, red heart = Favorite, crossed circle = Not interested.

## Structure

```
src/
  styles/index.css        design tokens (@theme) and shared utilities: glass, scroll-edge, skeleton
  api/
    schema.d.ts           generated from openapi.json; never edited by hand
    client.ts             the only file that calls the API: timeout, cancelling, kinds of errors
  types.ts                Film, Recommendation, Taste, Shelf, ForYouFeed, FeedState
  data/
    CatalogProvider.tsx   loads the catalog once; useCatalog() gives it to the screens
    LibraryProvider.tsx   useLibrary(): marks, actions, Undo; follows other tabs
    library.ts            the rules of the library, without React
    listing.ts            search, filters and order of a list, without React
    titleActions.ts       what a title offers in each state: words, icons, order, next step
    libraryStorage.ts     saving, loading and moving the old keys
    catalog.ts            films, series and lookup by id
    feed.ts               the API's page as hero, top pick and shelves
    reasons.ts            the API's facts as sentences
  hooks/
    useForYouFeed.ts      loading / error / empty / ready + retry; quiet refresh after an action
    useListing.ts         a list with its search and filters in the address
    useSteady.ts          keeps the page on screen still until the visitor moves on
    useTitleDetails.ts    main characters and related titles of one title
    usePageTitle.ts, useImageFallback.ts
  components/
    ui/                   building blocks: buttons, chips, posters, lists, messages, UndoNotice
    layout/               TabBar (mobile), TopNav (desktop), MobileHeader, BackButton
    film/                 Hero, PosterShelf, CharacterShelf, StarRating, Backdrop
    title/                every library control: TitleBar, TitleCard, TitleGrid, ListTools, QuickPanel
  screens/
    WelcomeScreen         works before the catalog is loaded
    CatalogGate           placeholder or error until the catalog is loaded
    Shell                 navigation and the For you feed, shared by the screens below
    for-you/ explore/ library/ title/ ProfileScreen NotFound
    picker/               choose favorites, mark what you have seen
  App.tsx                 the addresses
```

Rules the code follows:

- One button component (`GlassButton`), one chip (`Chip`) and one icon set (`Icon`) for the whole app.
- Liquid glass only over content (hero, posters). The main action is ivory; red is kept for favorites.
- Types: after a change in the API, run `uv run python scripts/export_openapi.py` in the main folder and `npm run api:types` here. `npm run api:check` tells whether the types match `openapi.json`.
- Artwork: the API serves it. `Poster` and `HeroArt` show the color card when a title has no image or it fails to load (`hooks/useImageFallback.ts`). The TMDB credit in Profile > Data appears only when the catalog has TMDB content.
- No ranking in the frontend. The order comes from the API; only the sentences are written here, from the API's facts. After an action, the next hero follows the API's own rule until the new page arrives.
