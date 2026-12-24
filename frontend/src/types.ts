import type { Schemas } from './api/client'

/** A film or series. The shape is the API's; see `Film` in src/recsys/api/schemas.py. */
export type Film = Schemas['Film']

/** A title with the reason it is recommended. */
export interface Recommendation {
  film: Film
  /** One line, e.g. "Because you love X2". */
  reason: string
  /** One or two sentences, shown on the top pick and on the title's page. */
  explanation: string
  /** Place in the model's own ranking, from 1. Null: the title has no ratings. */
  rank: number | null
  /** Shares a character with a pick. */
  related: boolean
}

export interface Taste {
  summary: string
  /** 0 = light, 1 = dark. */
  tone: number
}

export interface Shelf {
  id: Schemas['SectionId']
  title: string
  subtitle?: string
  items: Recommendation[]
}

export interface ForYouFeed {
  hero: Recommendation
  /** In display order. */
  shelves: Shelf[]
  taste: Taste
}

export type FeedState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'empty' }
  | {
      status: 'ready'
      feed: ForYouFeed
      /** Every recommendation seen for these favorites, so a title keeps its reason after an answer. */
      seen: ReadonlyMap<string, Recommendation>
    }
