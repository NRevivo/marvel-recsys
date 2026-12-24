/**
 * What the visitor told us about each title, kept on this device.
 *
 * A title has one mark or none. That is what makes contradictions impossible: nothing can be both
 * on the Watchlist and watched, or a favorite and "not interested". A favorite is a watched title
 * that the visitor loves, so the Watched list holds the favorites too.
 */
export type Mark = 'watchlist' | 'watched' | 'favorite' | 'notInterested'

export interface Entry {
  mark: Mark
  /** When the title came to its list (ms). Loving a watched title does not change it. */
  at: number
}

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
  const staysWatched = before && isWatched(before.mark) && mark && isWatched(mark)
  return applyPatch(library, { [id]: mark && { mark, at: staysWatched ? before.at : now } })
}

export function applyPatch(library: Library, patch: Patch): Library {
  const next: Record<string, Entry> = { ...library }
  for (const [id, entry] of Object.entries(patch)) {
    if (entry) next[id] = entry
    else delete next[id]
  }
  return next
}

export const isWatched = (mark: Mark | undefined) => mark === 'watched' || mark === 'favorite'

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

/** What happened, for the message with Undo. */
export function describeChange(title: string, before: Mark | undefined, after: Mark | undefined): string {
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
  return `${title} removed from Watched${before === 'favorite' ? ' and Favorites' : ''}`
}
