import { expect, test } from 'vitest'
import { idsIn } from './library'
import { LIBRARY_KEY, loadLibrary, saveLibrary } from './libraryStorage'

function storage(start: Record<string, unknown> = {}, full = false) {
  const items = new Map(Object.entries(start).map(([k, v]) => [k, typeof v === 'string' ? v : JSON.stringify(v)]))
  return {
    items,
    getItem: (key: string) => items.get(key) ?? null,
    removeItem: (key: string) => void items.delete(key),
    setItem: (key: string, value: string) => {
      if (full) throw new Error('QuotaExceededError')
      items.set(key, value)
    },
  }
}

const OLD = { picks: ['p1', 'p2', 'p3'], liked: ['l2', 'l1'], dismissed: ['d1'] }

test('the old lists become the library, in their order', () => {
  const store = storage(OLD)
  const library = loadLibrary(store, 1000)
  expect(idsIn(library, 'favorites')).toEqual(['p3', 'p2', 'p1']) // picks were saved oldest first
  expect(idsIn(library, 'watched')).toEqual(['p3', 'p2', 'p1'])
  expect(idsIn(library, 'watchlist')).toEqual(['l2', 'l1'])
  expect(idsIn(library, 'not-interested')).toEqual(['d1'])
  expect([...store.items.keys()]).toEqual([LIBRARY_KEY])
  expect(loadLibrary(store, 2000)).toEqual(library) // and again, from the new key
})

test('a title in two old lists keeps the stronger answer', () => {
  const library = loadLibrary(storage({ picks: ['a'], liked: ['a', 'b'], dismissed: ['b', 'c'] }), 1)
  expect(Object.entries(library).map(([id, e]) => [id, e.mark])).toEqual([['a', 'favorite'], ['b', 'watchlist'], ['c', 'notInterested']])
})

test('the old lists stay when the new library cannot be saved', () => {
  const store = storage(OLD, true)
  expect(Object.keys(loadLibrary(store, 1))).toHaveLength(6)
  expect([...store.items.keys()]).toEqual(['picks', 'liked', 'dismissed'])
})

test('damaged or missing data never stops the app', () => {
  expect(loadLibrary(null, 1)).toEqual({})
  expect(loadLibrary(storage({ picks: 'not json', liked: { a: 1 }, dismissed: [1, 'd'] }), 5)).toEqual({ d: { mark: 'notInterested', at: 5 } })
  const saved = { version: 1, titles: { a: { mark: 'watched', at: 3 }, b: { mark: 'loved' }, c: 7 } }
  expect(loadLibrary(storage({ [LIBRARY_KEY]: saved }), 1)).toEqual({ a: { mark: 'watched', at: 3 } })
})

const V1 = {
  library: { version: 1, titles: { a: { mark: 'favorite', at: 3 }, b: { mark: 'watchlist', at: 2 }, c: { mark: 'notInterested', at: 1 } } },
}

test('version 1 moves over as it is, and no favorite gets stars', () => {
  const store = storage(V1)
  expect(loadLibrary(store, 99)).toEqual(V1.library.titles)
  expect([...store.items.keys()]).toEqual([LIBRARY_KEY])
})

test('version 1 stays when version 2 cannot be saved', () => {
  const store = storage(V1, true)
  expect(loadLibrary(store, 99)).toEqual(V1.library.titles)
  expect([...store.items.keys()]).toEqual(['library'])
})

test('a tab that still runs version 1 cannot erase ratings', () => {
  const store = storage()
  const library = { a: { mark: 'watched', at: 1, rating: { stars: 4.5, at: 2 } } } as const
  saveLibrary(store, library)
  store.setItem('library', JSON.stringify(V1.library))
  expect(loadLibrary(store, 99)).toEqual(library)
})

test('a damaged rating is dropped and its title stays', () => {
  const at = 1
  const bad = [{ stars: 4.2, at }, { stars: 6, at }, { stars: 0, at }, { stars: '4', at }, 4, null]
  const titles = Object.fromEntries(bad.map((rating, i) => [`t${i}`, { mark: 'watched', at, rating }]))
  const waiting = { mark: 'watchlist', at, rating: { stars: 4, at } } // only watched titles have ratings
  const loaded = loadLibrary(storage({ [LIBRARY_KEY]: { version: 2, titles: { ...titles, waiting } } }), 9)
  expect(Object.keys(loaded)).toHaveLength(7)
  expect(Object.values(loaded).filter((e) => 'rating' in e)).toEqual([])
})

test('says when it could not save', () => {
  expect([saveLibrary(storage(), {}), saveLibrary(storage({}, true), {}), saveLibrary(null, {})]).toEqual([true, false, false])
})
