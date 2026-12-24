import { expect, test } from 'vitest'
import { applyAction, applyPatch, applyRating, describeChange, idsIn, nextMark, starsAt, watchedIds, type Action, type Entry, type Library, type Mark } from './library'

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

const entry = (mark: Mark | undefined, stars?: 3 | 4.5) =>
  mark && ({ mark, at: 1, ...(stars && { rating: { stars, at: 1 } }) } as Entry)

test('rating a title marks it as watched, and changes nothing else', () => {
  const rated = MARKS.map((mark) => applyRating(on(mark), 'a', 3.5, 9).a)
  const rating = { stars: 3.5, at: 9 }
  expect(rated).toEqual([
    { mark: 'watched', at: 9, rating }, // no mark
    { mark: 'watched', at: 9, rating }, // Watchlist
    { mark: 'watched', at: 1, rating }, // its place in the history does not move
    { mark: 'favorite', at: 1, rating },
    { mark: 'watched', at: 9, rating }, // Not interested
  ])
})

test('favorites and ratings never change each other', () => {
  const rated: Library = { a: { mark: 'watched', at: 1, rating: { stars: 2, at: 1 } } }
  const loved = applyAction(rated, 'a', 'addFavorite', 5)
  expect(loved.a).toEqual({ mark: 'favorite', at: 1, rating: { stars: 2, at: 1 } })
  expect(applyAction(loved, 'a', 'removeFavorite', 6)).toEqual(rated)
  expect(applyAction({}, 'a', 'addFavorite', 5).a.rating).toBeUndefined()
  expect(applyRating({}, 'a', 5, 5).a.mark).toBe('watched')
})

test('a rating can be changed, removed and brought back', () => {
  const first = applyRating({}, 'a', 4, 1)
  const second = applyRating(first, 'a', 2.5, 2)
  expect(second.a.rating).toEqual({ stars: 2.5, at: 2 })
  expect(applyRating(second, 'a', 2.5, 3)).toBe(second)
  const none = applyRating(second, 'a', null, 3)
  expect(none).toEqual({ a: { mark: 'watched', at: 1 } })
  expect(applyRating(none, 'a', null, 4)).toBe(none)
  expect(applyPatch(none, { a: second.a })).toEqual(second)
})

test('removing a rating from a title that is not in the library adds nothing', () => {
  expect(applyRating({}, 'a', null, 1)).toEqual({})
  expect(applyRating(on('watchlist'), 'a', null, 1)).toEqual(on('watchlist'))
})

test('a title that leaves Watched loses its rating, and undo brings both back', () => {
  const library: Library = { a: { mark: 'favorite', at: 1, rating: { stars: 4, at: 1 } } }
  const gone = applyAction(library, 'a', 'unmarkWatched', 2)
  expect(gone).toEqual({})
  expect(applyPatch(gone, { a: library.a })).toEqual(library)
})

test('order by rating: titles without one last, equal ratings latest first', () => {
  const library: Library = {
    old4: { mark: 'watched', at: 1, rating: { stars: 4, at: 1 } },
    none1: { mark: 'favorite', at: 2 },
    low: { mark: 'favorite', at: 3, rating: { stars: 0.5, at: 1 } },
    new4: { mark: 'watched', at: 4, rating: { stars: 4, at: 1 } },
    none2: { mark: 'watched', at: 5 },
    later: { mark: 'watchlist', at: 6 },
  }
  expect(watchedIds(library, 'recent')).toEqual(['none2', 'new4', 'low', 'none1', 'old4'])
  expect(watchedIds(library, 'rating-high')).toEqual(['new4', 'old4', 'low', 'none2', 'none1'])
  expect(watchedIds(library, 'rating-low')).toEqual(['low', 'new4', 'old4', 'none2', 'none1'])
})

test('the message says everything that changed', () => {
  const say = (from: Entry | undefined, to: Entry | undefined) => describeChange('X2', from, to)
  expect(say(entry('watchlist'), entry('watched'))).toBe('X2 moved to Watched')
  expect(say(undefined, entry('favorite'))).toBe('X2 added to Favorites and Watched')
  expect(say(entry('favorite'), entry('watched'))).toBe('X2 removed from Favorites. It stays in Watched')
  expect(say(entry('favorite', 3), entry('watched', 3))).toBe('X2 removed from Favorites. It stays in Watched')
  expect(say(entry('favorite'), undefined)).toBe('X2 removed from Watched and Favorites')
  expect(say(entry('watched', 4.5), undefined)).toBe('X2 removed from Watched, with your rating of 4.5')
  expect(say(entry('notInterested'), undefined)).toBe('X2 can be recommended again')
  expect(say(undefined, entry('watched', 3))).toBe('X2 rated 3 and marked as watched')
  expect(say(entry('watchlist'), entry('watched', 3))).toBe('X2 rated 3 and moved to Watched')
  expect(say(entry('favorite'), entry('favorite', 3))).toBe('X2 rated 3')
  expect(say(entry('watched', 3), entry('watched', 4.5))).toBe('X2: 3 changed to 4.5 stars')
  expect(say(entry('favorite', 3), entry('favorite'))).toBe('Rating removed. X2 stays in Favorites')
})

test('rating in a sorted list keeps the order it was sorted in', () => {
  const chosen: Library = {
    a: { mark: 'watched', at: 1, rating: { stars: 5, at: 1 } },
    b: { mark: 'watched', at: 2, rating: { stars: 2, at: 1 } },
  }
  const now = applyRating(chosen, 'a', 0.5, 9)
  expect(watchedIds(now, 'rating-high', chosen)).toEqual(['a', 'b'])
  expect(watchedIds(now, 'rating-high')).toEqual(['b', 'a'])
})

test('a place on the row of stars', () => {
  expect([-0.2, 0, 0.01, 0.1, 0.11, 0.5, 0.75, 0.999, 1, 1.4].map(starsAt)).toEqual([0.5, 0.5, 0.5, 0.5, 1, 2.5, 4, 5, 5, 5])
})

test('ratings change nothing in what the engine is asked', () => {
  const library: Library = { a: { mark: 'favorite', at: 1 }, b: { mark: 'watched', at: 2 }, c: { mark: 'watchlist', at: 3 } }
  const asked = (l: Library) => ({ picks: idsIn(l, 'favorites'), titles: Object.keys(l).sort() })
  const rated = applyRating(applyRating(library, 'a', 1, 9), 'b', 5, 9)
  expect(asked(rated)).toEqual(asked(library))
})
