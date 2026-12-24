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

test('says when it could not save', () => {
  expect([saveLibrary(storage(), {}), saveLibrary(storage({}, true), {}), saveLibrary(null, {})]).toEqual([true, false, false])
})
