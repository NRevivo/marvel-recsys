/** A film as the UI needs it. Will map 1:1 to the FastAPI response later. */
export interface Film {
  id: string
  title: string
  year: number
  runtime: string
  genres: string[]
  /** 0 = light, 1 = dark. Comes from the style features (SPEC 4). */
  tone: number
  blurb: string
  /** Placeholder art color until TMDB artwork is allowed (SPEC 10.2). */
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
