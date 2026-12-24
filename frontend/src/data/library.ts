/**
 * What the visitor told us about each title, kept on this device.
 *
 * A title has one mark or none. That is what makes contradictions impossible: nothing can be both
 * on the Watchlist and watched, or a favorite and "not interested". A favorite is a watched title
 * that the visitor loves, so the Watched list holds the favorites too.
 *
 * A rating belongs to a watched title. "I love it" and "how good was it" are two answers: neither
 * is ever made from the other, and a favorite can have 2 stars or no rating at all.
 */
export type WatchedMark = 'watched' | 'favorite'
export type Mark = 'watchlist' | 'notInterested' | WatchedMark

/** The MovieLens scale: 0.5 to 5 in half steps. */
export const STARS = [0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5] as const
export type Stars = (typeof STARS)[number]

/** The stars at a place along the row: 0 is its start, 1 its end. */
export const starsAt = (place: number) => Math.min(5, Math.max(0.5, Math.ceil(place * 10) / 2)) as Stars

export interface Rating {
  stars: Stars
  /** When it was given or last changed (ms). */
  at: number
}

/** `at`: when the title came to its list (ms). Loving or rating a watched title does not change it. */
export type Entry =
  | { mark: WatchedMark; at: number; rating?: Rating }
  | { mark: 'watchlist' | 'notInterested'; at: number; rating?: undefined }

/** Title id -> its entry. A title without a mark has no entry. */
export type Library = Readonly<Record<string, Entry>>

/** Earlier entries, to put back. Undefined: the title had no mark. */
export type Patch = Record<string, Entry | undefined>

export type Action =
  | 'addToWatchlist'
  | 'removeFromWatchlist'
  | 'markWatched'
  | 'unmarkWatched'
  | 'addFavorite'
  | 'removeFavorite'
  | 'markNotInterested'
  | 'clearNotInterested'

/** The mark after an action. Undefined: no mark. The same mark: the action does not apply. */
export function nextMark(mark: Mark | undefined, action: Action): Mark | undefined {
  const seen = mark === 'watched' || mark === 'favorite'
  switch (action) {
    case 'addToWatchlist':
      return seen ? mark : 'watchlist'
    case 'removeFromWatchlist':
      return mark === 'watchlist' ? undefined : mark
    case 'markWatched':
      return seen ? mark : 'watched'
    case 'unmarkWatched':
      return seen ? undefined : mark
    case 'addFavorite':
      return 'favorite'
    case 'removeFavorite':
      return mark === 'favorite' ? 'watched' : mark
    case 'markNotInterested':
      return seen ? mark : 'notInterested'
    case 'clearNotInterested':
      return mark === 'notInterested' ? undefined : mark
  }
}

/** The library after an action; the same object when nothing changes. */
export function applyAction(library: Library, id: string, action: Action, now: number): Library {
  const before = library[id]
  const mark = nextMark(before?.mark, action)
  if (mark === before?.mark) return library
  if (!mark) return applyPatch(library, { [id]: undefined })
  const watched = watchedPart(before)
  return applyPatch(library, { [id]: isWatched(mark) && watched ? { ...watched, mark } : { mark, at: now } })
}

/** The library with a new rating, or without one (null). A title that gets a rating is watched. */
export function applyRating(library: Library, id: string, stars: Stars | null, now: number): Library {
  const before = library[id]
  if ((before?.rating?.stars ?? null) === stars) return library
  const { rating: _, ...watched } = watchedPart(before) ?? { mark: 'watched' as const, at: now }
  return applyPatch(library, { [id]: stars ? { ...watched, rating: { stars, at: now } } : watched })
}

const watchedPart = (entry: Entry | undefined) =>
  entry && (entry.mark === 'watched' || entry.mark === 'favorite') ? entry : undefined

export function applyPatch(library: Library, patch: Patch): Library {
  const next: Record<string, Entry> = { ...library }
  for (const [id, entry] of Object.entries(patch)) {
    if (entry) next[id] = entry
    else delete next[id]
  }
  return next
}

export const isWatched = (mark: Mark | undefined): mark is WatchedMark => mark === 'watched' || mark === 'favorite'

/** The four lists of My library, by the name in their address. */
export const COLLECTIONS = ['watchlist', 'watched', 'favorites', 'not-interested'] as const
export type Collection = (typeof COLLECTIONS)[number]

const BELONGS: Record<Collection, (mark: Mark) => boolean> = {
  watchlist: (mark) => mark === 'watchlist',
  watched: isWatched,
  favorites: (mark) => mark === 'favorite',
  'not-interested': (mark) => mark === 'notInterested',
}

/** Ids in a collection, latest first. */
export function idsIn(library: Library, collection: Collection): string[] {
  return Object.entries(library)
    .filter(([, entry]) => BELONGS[collection](entry.mark))
    .sort(([, a], [, b]) => b.at - a.at)
    .map(([id]) => id)
}

/** How My library can order the watched titles. */
export const SORTS = ['recent', 'rating-high', 'rating-low'] as const
export type Sort = (typeof SORTS)[number]

/**
 * Watched ids. By rating: titles without one come last, equal ratings stay latest first.
 * `ratings`: the library whose ratings decide the order, when it is not the current one.
 */
export function watchedIds(library: Library, sort: Sort, ratings: Library = library): string[] {
  const ids = idsIn(library, 'watched')
  if (sort === 'recent') return ids
  const direction = sort === 'rating-high' ? -1 : 1
  const place = (id: string) => {
    const rating = (ratings[id] ?? library[id]).rating
    return rating ? direction * rating.stars : Infinity
  }
  // Array.sort keeps the order of equal places. The difference of two Infinity is not a number.
  return ids.sort((a, b) => (place(a) === place(b) ? 0 : place(a) - place(b)))
}

/** What happened, for the message with Undo. */
export function describeChange(title: string, from: Entry | undefined, to: Entry | undefined): string {
  const [before, after] = [from?.mark, to?.mark]
  const [old, rated] = [from?.rating?.stars, to?.rating?.stars]
  if (rated && old !== rated) {
    if (old) return `${title}: ${old} changed to ${rated} stars`
    const moved = isWatched(before) ? '' : before === 'watchlist' ? ' and moved to Watched' : ' and marked as watched'
    return `${title} rated ${rated}${moved}`
  }
  if (old && after && !rated) return `Rating removed. ${title} stays in ${after === 'favorite' ? 'Favorites' : 'Watched'}`
  if (after === 'watchlist') return `${title} added to Watchlist`
  if (after === 'notInterested') {
    return before === 'watchlist' ? `${title} moved to Not interested` : `${title} won't be recommended`
  }
  if (after === 'favorite') return `${title} added to Favorites${before === 'watched' ? '' : ' and Watched'}`
  if (after === 'watched') {
    if (before === 'favorite') return `${title} removed from Favorites. It stays in Watched`
    return before === 'watchlist' ? `${title} moved to Watched` : `${title} marked as watched`
  }
  if (before === 'watchlist') return `${title} removed from Watchlist`
  if (before === 'notInterested') return `${title} can be recommended again`
  return `${title} removed from Watched${before === 'favorite' ? ' and Favorites' : ''}${old ? `, with your rating of ${old}` : ''}`
}
