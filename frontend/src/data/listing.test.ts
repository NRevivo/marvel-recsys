import { expect, test } from 'vitest'
import type { Library } from './library'
import { arrange, matchOf, readListing } from './listing'
import { film } from './testing'

const listing = (query = '') => readListing(new URLSearchParams(query))
const titles = [
  film('a', { title: 'The Avengers', year: 2012 }),
  film('f', { title: 'Fantastic Four', year: 2005 }),
  film('l', { title: 'Loki', year: 2021, kind: 'series', genres: ['Fantasy'] }),
  film('m', { title: 'Ant-Man', year: 2015 }),
]
const ids = (query: string, library: Library = {}) => arrange(titles, listing(query), library).map((f) => f.id).join('')

test('spelling details do not matter in a search', () => {
  for (const q of ['spiderman', 'spider man', 'SPIDER-MAN', 'man home', 'home']) expect(matchOf('Spider-Man: No Way Home', q), q).toBe(2)
  for (const q of ['xmen', 'x men', 'x-men 97', "x-men '97"]) expect(matchOf("X-Men '97", q), q).toBe(2)
  expect(matchOf('Deadpool & Wolverine', 'deadpool and wolverine')).toBe(2)
  expect(matchOf('Thor', 'loki')).toBe(0)
})

test('a word that starts with the search comes before one that contains it', () => {
  expect(ids('q=ant')).toBe('mf')
})

test('order and filters', () => {
  expect(ids('')).toBe('aflm')
  expect(ids('sort=newest')).toBe('lmaf')
  expect(ids('sort=oldest')).toBe('faml')
  expect(ids('sort=title')).toBe('mafl')
  expect(ids('kind=series')).toBe('l')
  expect(ids('genre=Fantasy')).toBe('l')
})

test('by rating: titles without one come last both ways, equal ratings keep their order', () => {
  const library: Library = {
    a: { mark: 'favorite', at: 1 },
    f: { mark: 'watched', at: 1, rating: { stars: 4, at: 1 } },
    l: { mark: 'watched', at: 1, rating: { stars: 0.5, at: 1 } },
    m: { mark: 'watched', at: 1, rating: { stars: 4, at: 1 } },
  }
  expect(ids('sort=rating-high', library)).toBe('fmla')
  expect(ids('sort=rating-low', library)).toBe('lfma')
  expect(ids('show=unrated', library)).toBe('a')
  expect(ids('show=unwatched', library)).toBe('')
})

test('an unknown value in the address is ignored', () => {
  expect(listing('sort=x&kind=y&show=z')).toEqual({ q: '', sort: 'default' })
})
