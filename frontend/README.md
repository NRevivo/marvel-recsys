# Frontend

Mobile-first React app for the Marvel recommender. React + Vite + TypeScript + Tailwind v4.

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # typecheck + production build
```

Preview a For you state without a backend: `?state=loading`, `?state=error`, `?state=empty`, `?state=ready`.

## Structure

```
src/
  styles/index.css        design tokens (@theme) and shared utilities: glass, glass-tint, scroll-edge, skeleton
  types.ts                Film, Recommendation, Taste, ForYouFeed, FeedState
  data/
    catalog.ts            the full catalog (118 titles) from data/processed/app_catalog.json
    api.ts                the only place that fetches data; mock today, FastAPI at milestone 9
  hooks/
    useForYouFeed.ts      loading / error / empty / ready + retry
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
    IntroScreen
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
- Data: before `npm run dev`, run `uv run python scripts/fetch_artwork.py` then `uv run python scripts/export_app_catalog.py` (writes `data/processed/app_catalog.json`, gitignored). Onboarding lists films only; Browse lists films and series.
- Artwork: `vite.config.ts` serves `../data/images` at `/artwork/...` (run `uv run python scripts/fetch_artwork.py` first; the images are gitignored). `Poster` and `HeroArt` fall back to the color card if an image is missing (`hooks/useImageFallback.ts`). TMDB credit is in Profile > Data.
- No ranking in the frontend. Recommendations and reasons come from the API.
