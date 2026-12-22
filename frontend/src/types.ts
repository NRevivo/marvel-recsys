/** A film or series as the UI needs it. Same shape as data/processed/app_catalog.json. */
export interface Film {
  id: string
  /** IMDb id, e.g. tt0371746. Joins the UI to the catalog and the artwork files. */
  imdbId: string
  kind: 'film' | 'series'
  title: string
  year: number
  /** '2h 6m' for a film, '3 seasons' for a series. */
  runtime: string
  genres: string[]
  /** 0 = light, 1 = dark. Comes from the style features. */
  tone: number
  blurb: string
  /** Card color: shown while artwork loads, and as the fallback when there is none. */
  color: string
  posterUrl?: string
  backdropUrl?: string
}

/** Anything the detail sheet can show: a plain film, or a recommendation with its reason. */
export interface FilmItem {
  film: Film
  reason?: string
  explanation?: string
}

export interface Recommendation extends FilmItem {
  /** One line, e.g. "Because you picked Guardians of the Galaxy". */
  reason: string
  /** Longer sentence shown on the top pick and in the detail sheet. */
  explanation?: string
}

export interface Taste {
  summary: string
  /** 0 = light, 1 = dark. */
  tone: number
}

export interface ForYouFeed {
  hero: Recommendation
  topPick: Recommendation
  sameStyle: Recommendation[]
  somethingDifferent: Recommendation[]
  taste: Taste
}

export type FeedState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'empty' }
  | { status: 'ready'; feed: ForYouFeed }
