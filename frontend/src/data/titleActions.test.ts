import { expect, test } from 'vitest'
import type { Mark } from './library'
import { leadOf, togglesOf } from './titleActions'

const MARKS: (Mark | undefined)[] = [undefined, 'watchlist', 'watched', 'favorite', 'notInterested']
const on = (mark?: Mark) => togglesOf(mark).filter((t) => t.isOn).map((t) => t.name)
const available = (mark?: Mark) => togglesOf(mark).filter((t) => t.isAvailable).map((t) => t.label)

test('the switches always come in the same order', () => {
  for (const mark of MARKS) expect(togglesOf(mark).map((t) => t.name)).toEqual(['watchlist', 'watched', 'favorite', 'notInterested'])
})

test('a favorite is also watched; every other mark is one switch', () => {
  expect(MARKS.map(on)).toEqual([[], ['watchlist'], ['watched'], ['watched', 'favorite'], ['notInterested']])
})

test('only moves that change something are offered', () => {
  expect(available()).toEqual(['Add to Watchlist', 'Mark as watched', 'Add to Favorites', 'Not interested'])
  expect(available('watchlist')).toEqual(['Remove from Watchlist', 'Mark as watched', 'Add to Favorites', 'Not interested'])
  expect(available('watched')).toEqual(['Remove from Watched', 'Add to Favorites'])
  expect(available('favorite')).toEqual(['Remove from Watched', 'Remove from Favorites'])
  expect(available('notInterested')).toEqual(['Add to Watchlist', 'Mark as watched', 'Add to Favorites', 'Bring back'])
})

test('the next step follows the state', () => {
  expect(MARKS.map((mark) => leadOf(mark)?.label)).toEqual(['Add to Watchlist', 'Mark as watched', undefined, undefined, 'Bring back'])
})
