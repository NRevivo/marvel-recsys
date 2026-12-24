import type { Schemas } from '../api/client'
import type { Film } from '../types'

/** Small stand-ins for the API's bodies, for tests only. */
export const film = (id: string, more: Partial<Film> = {}): Film => ({
  id, imdbId: id, kind: 'film', title: `Film ${id}`, year: 2010, runtime: '2h 0m', genres: ['Action'], tone: 0.5,
  blurb: '', color: '#000000', ...more,
})

export const facts = (
  reasonType: Schemas['ReasonType'],
  characters: Record<string, string[]> = {},
  more: Partial<Schemas['Explanation']> = {},
): Schemas['Explanation'] => ({
  reasonType,
  scoringStrategy: 'hybrid',
  sourceIds: [...new Set(Object.values(characters).flat())],
  sharedCharacters: Object.entries(characters).map(([name, sourceIds]) => ({ id: name, name, sourceIds })),
  ...more,
})

export const item = (id: string, hybridRank: number | null, explanation: Schemas['Explanation']): Schemas['RecommendedTitle'] => ({
  film: film(id), position: 1, hybridRank, score: { value: 0.5, type: 'liked_probability', parts: {} }, explanation,
})
