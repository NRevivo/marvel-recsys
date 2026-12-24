import type { Film } from '../types'
import { isWatched, type Library } from './library'

/**
 * Searching, filtering and ordering a list of titles. My library and Explore use the same rules,
 * and both keep the choices in the page's address.
 */
export const SORTS = ['default', 'newest', 'oldest', 'title', 'rating-high', 'rating-low'] as const
export type Sort = (typeof SORTS)[number]

export interface Listing {
  q: string
  kind?: 'film' | 'series'
  genre?: string
  /** unrated: watched and without stars. unwatched: leaves out what you have seen. */
  show?: 'unrated' | 'unwatched'
  sort: Sort
}

export function readListing(params: URLSearchParams): Listing {
  const pick = <T extends string>(name: string, allowed: readonly T[]) => allowed.find((value) => value === params.get(name))
  return {
    q: params.get('q') ?? '',
    kind: pick('kind', ['film', 'series']),
    genre: params.get('genre') ?? undefined,
    show: pick('show', ['unrated', 'unwatched']),
    sort: pick('sort', SORTS) ?? 'default',
  }
}

/** Something is left out of the list. The order alone does not count. */
export const isFiltered = ({ q, kind, genre, show }: Listing) => Boolean(q.trim() || kind || genre || show)

/**
 * The titles to show, in order. The default order is the one they come in.
 * `library`: as it was when the visitor chose the order and filters, so a title does not jump away
 * from under the hand that rates it.
 */
export function arrange(films: Film[], { q, kind, genre, show, sort }: Listing, library: Library): Film[] {
  const starsOf = (film: Film) => library[film.id]?.rating?.stars
  const found = films.filter(
    (film) =>
      (!kind || film.kind === kind) &&
      (!genre || film.genres.includes(genre)) &&
      (show !== 'unrated' || !starsOf(film)) &&
      (show !== 'unwatched' || !isWatched(library[film.id]?.mark)) &&
      matchOf(film.title, q) > 0,
  )
  // Array.sort keeps the order of equal places.
  switch (sort) {
    case 'default':
      return found.sort((a, b) => matchOf(b.title, q) - matchOf(a.title, q))
    case 'newest':
      return found.sort((a, b) => b.year - a.year)
    case 'oldest':
      return found.sort((a, b) => a.year - b.year)
    case 'title':
      return found.sort((a, b) => nameOf(a).localeCompare(nameOf(b), 'en', { numeric: true }))
    // Titles without a rating come last both ways.
    case 'rating-high':
      return found.sort((a, b) => (starsOf(b) ?? 0) - (starsOf(a) ?? 0))
    case 'rating-low':
      return found.sort((a, b) => (starsOf(a) ?? 9) - (starsOf(b) ?? 9))
  }
}

/** "The Avengers" is under A. */
const nameOf = (film: Film) => film.title.replace(/^The /, '')

/**
 * 2: a word of the title starts with the search. 1: found inside a word. 0: not found.
 * Hyphens, accents and spaces do not matter: "spiderman" and "x men" find Spider-Man and X-Men.
 */
export function matchOf(title: string, q: string): 0 | 1 | 2 {
  const words = plain(q)
  if (words.length === 0) return 2
  const name = plain(title)
  if (words.every((word) => name.some((part) => part.startsWith(word)))) return 2
  const joined = words.join('')
  if (name.some((_, i) => name.slice(i).join('').startsWith(joined))) return 2
  return words.every((word) => name.some((part) => part.includes(word))) ? 1 : 0
}

const plain = (text: string) =>
  text.normalize('NFD').replace(/[\u0300-\u036f'’.]/g, '').replace(/&/g, ' and ').toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean)
