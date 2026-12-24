import { expect, test } from 'vitest'
import type { Schemas } from '../api/client'
import { toCatalog } from './catalog'
import { toFeed, withoutAnswered } from './feed'
import { facts, film, item } from './testing'

const catalog = toCatalog({ usesTmdb: false, items: [film('p1', { title: 'X2' }), film('p2', { title: 'Blade' })] })
const linked = (...picks: string[]) => facts('shared_characters', { Logan: picks })
const unrated = facts('shared_characters', { Logan: ['p1'] }, { scoringStrategy: 'content_similarity' })

const page = (sections: Schemas['ShelfSection'][], hero = item('h', 1, linked('p1'))): Schemas['RecommendationsResponse'] => ({
  modelVersion: 'test', scenario: 'collaborative' as Schemas['Scenario'], hero, heroStrategy: 'related_to_picks',
  sections, hiddenSections: [], taste: { tone: 0.2 },
})
const full = page([
  { id: 'because_you_liked', items: [item('a', 5, linked('p1')), item('b', 6, linked('p1'))] },
  { id: 'explore', items: [item('e', null, unrated)] },
  { id: 'fan_favorites', items: [item('f', 2, facts('fan_favorite')), item('g', 3, facts('fan_favorite', { Logan: ['p1'] }))] },
])
const feed = toFeed(full, ['p1', 'p2'], catalog)!
const seen = (...ids: string[]) => {
  const { hero, topPick, shelves } = withoutAnswered(feed, new Set(ids))
  return { hero: hero?.film.id, topPick: topPick?.film.id, rest: shelves.map((s) => s.items.map((r) => r.film.id).join()) }
}

test('keeps the order of the API and its shelves', () => {
  expect(feed.shelves.map((s) => s.id)).toEqual(['because_you_liked', 'explore', 'fan_favorites'])
  expect(feed.hero.reason).toBe('Because you love X2')
})

test('no hero means nothing is left', () => {
  expect(toFeed({ ...full, hero: null }, ['p1'], catalog)).toBeNull()
})

test('a shelf that the app does not know is left out', () => {
  const unknown = { id: 'new_shelf' as Schemas['SectionId'], items: [] }
  expect(toFeed(page([unknown]), ['p1'], catalog)!.shelves).toEqual([])
})

test('the personal shelf names a pick only when every title is linked to it', () => {
  const title = (...items: Schemas['RecommendedTitle'][]) =>
    toFeed(page([{ id: 'because_you_liked', items }]), ['p1', 'p2'], catalog)!.shelves[0].title
  expect(title(item('a', 5, linked('p2', 'p1')), item('b', 6, linked('p1')))).toBe('Because you love X2')
  expect(title(item('a', 5, linked('p1')), item('b', 6, linked('p2')))).toBe('Because of your favorites')
})

test('the first personal title is the top pick, and no title is shown twice', () => {
  expect(seen()).toEqual({ hero: 'h', topPick: 'a', rest: ['b', 'e', 'f,g'] })
})

test('after the hero comes the best ranked title that shares a character', () => {
  // f ranks higher but has no link to the picks; g is the API's next choice.
  expect(seen('h')).toEqual({ hero: 'g', topPick: 'a', rest: ['b', 'e', 'f'] })
  expect(seen('h', 'g', 'a')).toEqual({ hero: 'b', topPick: undefined, rest: ['e', 'f'] })
  expect(seen('h', 'g', 'a', 'b')).toMatchObject({ hero: 'f' })
  expect(seen('h', 'g', 'a', 'b', 'f')).toMatchObject({ hero: 'e' })
  expect(seen('h', 'g', 'a', 'b', 'f', 'e')).toEqual({ hero: undefined, topPick: undefined, rest: [] })
})
