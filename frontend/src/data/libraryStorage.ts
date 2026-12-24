import type { Entry, Library, Mark } from './library'

export const LIBRARY_KEY = 'library'
const VERSION = 1
const MARKS: readonly string[] = ['watchlist', 'watched', 'favorite', 'notInterested'] satisfies Mark[]

/** Before the library, each answer had its own list of ids. The first one that has a title wins. */
const OLD_LISTS: { key: string; mark: Mark; newestFirst: boolean }[] = [
  { key: 'picks', mark: 'favorite', newestFirst: false },
  { key: 'liked', mark: 'watchlist', newestFirst: true },
  { key: 'dismissed', mark: 'notInterested', newestFirst: true },
]

type Store = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>

/** The saved library. On the first visit after the change, it is made from the old lists. */
export function loadLibrary(store: Store | null, now: number): Library {
  if (!store) return {}
  const saved = parse(store.getItem(LIBRARY_KEY))
  if (isRecord(saved) && isRecord(saved.titles)) return validEntries(saved.titles)

  const library = fromOldLists(store, now)
  // The old lists go only when the new library can be read back in full.
  if (saveLibrary(store, library) && sameTitles(loadSaved(store), library)) {
    OLD_LISTS.forEach(({ key }) => store.removeItem(key))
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

function loadSaved(store: Store): Library {
  const saved = parse(store.getItem(LIBRARY_KEY))
  return isRecord(saved) && isRecord(saved.titles) ? validEntries(saved.titles) : {}
}

const sameTitles = (a: Library, b: Library) =>
  Object.keys(b).every((id) => a[id]?.mark === b[id].mark) && Object.keys(a).length === Object.keys(b).length

function validEntries(titles: Record<string, unknown>): Library {
  const library: Record<string, Entry> = {}
  for (const [id, entry] of Object.entries(titles)) {
    if (isRecord(entry) && MARKS.includes(entry.mark as string)) {
      library[id] = { mark: entry.mark as Mark, at: typeof entry.at === 'number' ? entry.at : 0 }
    }
  }
  return library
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
