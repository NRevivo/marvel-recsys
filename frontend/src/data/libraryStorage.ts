import { isWatched, STARS, type Entry, type Library, type Mark, type Rating, type Stars } from './library'

/**
 * Version 2 added ratings. It has its own key because a tab that still runs version 1 saves only the
 * fields it knows, and would erase the ratings.
 */
export const LIBRARY_KEY = 'library-v2'
const VERSION = 2
const VERSION_1_KEY = 'library'
const MARKS: readonly string[] = ['watchlist', 'watched', 'favorite', 'notInterested'] satisfies Mark[]

/** Before the library, each answer had its own list of ids. The first one that has a title wins. */
const OLD_LISTS: { key: string; mark: Mark; newestFirst: boolean }[] = [
  { key: 'picks', mark: 'favorite', newestFirst: false },
  { key: 'liked', mark: 'watchlist', newestFirst: true },
  { key: 'dismissed', mark: 'notInterested', newestFirst: true },
]

type Store = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>

/** The saved library. On the first visit after a change of format, it is made from the older data. */
export function loadLibrary(store: Store | null, now: number): Library {
  if (!store) return {}
  const saved = savedTitles(store, LIBRARY_KEY)
  if (saved) return saved

  const library = savedTitles(store, VERSION_1_KEY) ?? fromOldLists(store, now)
  // The older data goes only when the new library can be read back in full.
  if (saveLibrary(store, library) && isSame(savedTitles(store, LIBRARY_KEY), library)) {
    ;[VERSION_1_KEY, ...OLD_LISTS.map(({ key }) => key)].forEach((key) => store.removeItem(key))
  }
  return library
}

/** False when the browser refuses: storage is full or blocked. */
export function saveLibrary(store: Store | null, library: Library): boolean {
  try {
    store?.setItem(LIBRARY_KEY, JSON.stringify({ version: VERSION, titles: library }))
    return store !== null
  } catch {
    return false
  }
}

/** Reading `localStorage` itself throws when the browser blocks it. */
export function browserStorage(): Storage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

function fromOldLists(store: Store, now: number): Library {
  const library: Record<string, Entry> = {}
  for (const { key, mark, newestFirst } of OLD_LISTS) {
    const value = parse(store.getItem(key))
    const ids = Array.isArray(value) ? value.filter((id) => typeof id === 'string') : []
    // One ms apart, so that each list keeps its order.
    ids.forEach((id, i) => {
      library[id] ??= { mark, at: now - (newestFirst ? i : ids.length - 1 - i) }
    })
  }
  return library
}

function savedTitles(store: Store, key: string): Library | null {
  const saved = parse(store.getItem(key))
  return isRecord(saved) && isRecord(saved.titles) ? validEntries(saved.titles) : null
}

const isSame = (a: Library | null, b: Library) => JSON.stringify(a) === JSON.stringify(b)

function validEntries(titles: Record<string, unknown>): Library {
  const library: Record<string, Entry> = {}
  for (const [id, entry] of Object.entries(titles)) {
    if (!isRecord(entry) || !MARKS.includes(entry.mark as string)) continue
    const mark = entry.mark as Mark
    const at = typeof entry.at === 'number' ? entry.at : 0
    // A damaged rating is dropped; the title stays.
    const rating = isWatched(mark) ? validRating(entry.rating) : undefined
    library[id] = isWatched(mark) && rating ? { mark, at, rating } : { mark, at }
  }
  return library
}

function validRating(value: unknown): Rating | undefined {
  if (!isRecord(value) || !STARS.includes(value.stars as Stars)) return undefined
  return { stars: value.stars as Stars, at: typeof value.at === 'number' ? value.at : 0 }
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

function parse(text: string | null): unknown {
  try {
    return text === null ? null : JSON.parse(text)
  } catch {
    return null
  }
}
