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

## Structure

```
src/
  styles/index.css        design tokens (@theme) and shared utilities: glass, glass-tint, scroll-edge, skeleton
  api/
    schema.d.ts           generated from openapi.json; never edited by hand
    client.ts             the only file that calls the API: timeout, cancelling, kinds of errors
  types.ts                Film, Recommendation, Taste, Shelf, ForYouFeed, FeedState
  data/
    CatalogProvider.tsx   loads the catalog once; useCatalog() gives it to the screens
    catalog.ts            films, series and lookup by id
    feed.ts               the API's page as hero, top pick and shelves
    reasons.ts            the API's facts as sentences
  hooks/
    useForYouFeed.ts      loading / error / empty / ready + retry; quiet refresh after an answer
    useStoredState.ts     picks and answers kept in localStorage
  components/
    ui/                   building blocks with no app knowledge
      Icon, GlassButton, Chip, Poster, PosterStack, ToneMeter, SectionHeader,
      PageTitle, SearchField, Skeleton, StateMessage, Sheet, ListGroup
    layout/               navigation shared by mobile and desktop
      navigation.ts (tabs), TabBar (mobile), TopNav (desktop), MobileHeader
    film/                 film-specific pieces
      HeroArt, Hero, FilmActions, PosterShelf, FilmGrid, TasteCard, TopPickCard,
      DetailSheet, SearchNoResults
  screens/
    IntroScreen           works before the catalog is loaded
    CatalogGate           placeholder or error until the catalog is loaded
    onboarding/           OnboardingScreen, PickCard
    MainScreen            tabs, shared detail sheet, profile sheet, the For you feed
    for-you/              ForYouScreen, ForYouStates (skeleton, error, empty)
    browse/               BrowseScreen: search and genre filter over the catalog
    my-picks/             MyPicksScreen: films you're in for, and your starting picks
    ProfileSheet          your taste, counts, edit picks, bring back skipped, reset
  App.tsx                 screen flow and saved state: intro → onboarding → main
```

Rules the code follows:

- One button component (`GlassButton`), one chip (`Chip`), one sheet (`Sheet`) and one icon set (`Icon`) for the whole app.
- Liquid glass only over content (hero, posters). Red-tinted glass only for the primary action.
- Types: after a change in the API, run `uv run python scripts/export_openapi.py` in the main folder and `npm run api:types` here. `npm run api:check` tells whether the types match `openapi.json`.
- Artwork: the API serves it. `Poster` and `HeroArt` show the color card when a title has no image or it fails to load (`hooks/useImageFallback.ts`). The TMDB credit in Profile > Data appears only when the catalog has TMDB content.
- No ranking in the frontend. The order comes from the API; only the sentences are written here, from the API's facts. After an answer, the next hero follows the API's own rule until the new page arrives.
