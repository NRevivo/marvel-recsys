import { expect, test } from 'vitest'
import { applyAction, applyPatch, describeChange, idsIn, nextMark, type Action, type Library, type Mark } from './library'

const MARKS: (Mark | undefined)[] = [undefined, 'watchlist', 'watched', 'favorite', 'notInterested']
const on = (mark: Mark | undefined): Library => (mark ? { a: { mark, at: 1 } } : {})

test('every action from every mark', () => {
  const table: Record<Action, (Mark | undefined)[]> = {
    //                    none            watchlist        watched     favorite    notInterested
    addToWatchlist:      ['watchlist',     'watchlist',     'watched',  'favorite', 'watchlist'],
    removeFromWatchlist: [undefined,       undefined,       'watched',  'favorite', 'notInterested'],
    markWatched:         ['watched',       'watched',       'watched',  'favorite', 'watched'],
    unmarkWatched:       [undefined,       'watchlist',     undefined,  undefined,  'notInterested'],
    addFavorite:         ['favorite',      'favorite',      'favorite', 'favorite', 'favorite'],
    removeFavorite:      [undefined,       'watchlist',     'watched',  'watched',  'notInterested'],
    markNotInterested:   ['notInterested', 'notInterested', 'watched',  'favorite', 'notInterested'],
    clearNotInterested:  [undefined,       'watchlist',     'watched',  'favorite', undefined],
  }
  for (const [action, expected] of Object.entries(table)) {
    expect(MARKS.map((mark) => nextMark(mark, action as Action)), action).toEqual(expected)
  }
})

test('a favorite is in Watched too, and stays there when it stops being a favorite', () => {
  const loved = applyAction({}, 'a', 'addFavorite', 5)
  expect([idsIn(loved, 'watched'), idsIn(loved, 'favorites')]).toEqual([['a'], ['a']])
  const watched = applyAction(loved, 'a', 'removeFavorite', 9)
  expect([idsIn(watched, 'watched'), idsIn(watched, 'favorites')]).toEqual([['a'], []])
  expect(watched.a.at).toBe(5) // its place in the history does not move
})

test('watching a title takes it off the Watchlist', () => {
  const library = applyAction(on('watchlist'), 'a', 'markWatched', 2)
  expect([idsIn(library, 'watchlist'), idsIn(library, 'watched')]).toEqual([[], ['a']])
})

test('an action that changes nothing gives back the same library', () => {
  const library = on('favorite')
  expect(applyAction(library, 'a', 'markWatched', 2)).toBe(library)
})

test('putting the earlier entry back undoes any action', () => {
  for (const mark of MARKS) {
    for (const action of ['addToWatchlist', 'markWatched', 'unmarkWatched', 'addFavorite', 'markNotInterested'] as Action[]) {
      const before = on(mark)
      expect(applyPatch(applyAction(before, 'a', action, 9), { a: before.a })).toEqual(before)
    }
  }
})

test('the latest comes first', () => {
  const library: Library = { a: { mark: 'watched', at: 1 }, b: { mark: 'favorite', at: 3 }, c: { mark: 'watched', at: 2 } }
  expect(idsIn(library, 'watched')).toEqual(['b', 'c', 'a'])
})

test('the message says everything that changed', () => {
  expect(describeChange('X2', 'watchlist', 'watched')).toBe('X2 moved to Watched')
  expect(describeChange('X2', undefined, 'favorite')).toBe('X2 added to Favorites and Watched')
  expect(describeChange('X2', 'favorite', 'watched')).toBe('X2 removed from Favorites. It stays in Watched')
  expect(describeChange('X2', 'favorite', undefined)).toBe('X2 removed from Watched and Favorites')
  expect(describeChange('X2', 'notInterested', undefined)).toBe('X2 can be recommended again')
})
