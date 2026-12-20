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
    catalog.ts            placeholder films (colors stand in for artwork)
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
- `Poster` and `HeroArt` switch to real TMDB images once `posterUrl` / `backdropUrl` exist.
- No ranking in the frontend. Recommendations and reasons come from the API.
