import type { Schemas } from '../api/client'
import type { Film } from '../types'
import type { Catalog } from './catalog'

type Explanation = Schemas['Explanation']

/** Names that several people carry. When one of them is listed too, the person is enough. */
const WORN_BY: Record<string, string[]> = {
  'Spider-Man': ['Peter Parker', 'Miles Morales', 'Ben Reilly'],
  'Captain America': ['Steve Rogers', 'Sam Wilson'],
  'Black Panther': ['Shuri'],
}

/** ['a', 'b', 'c'] -> 'a, b and c' */
export const listed = (words: string[]) =>
  words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`

/**
 * Turns the API's facts into one line (`reason`) and one or two sentences (`explanation`).
 * Every text says only what the facts say: which picks and characters a title is linked to, that it
 * ranks high for everyone, or that it follows other characters.
 */
export function describe(facts: Explanation, catalog: Catalog): { reason: string; explanation: string } {
  const names = facts.sharedCharacters.map((c) => c.name)
  const people = facts.sharedCharacters.filter((c) => !WORN_BY[c.name]?.some((n) => names.includes(n))).slice(0, 2)
  const who = listed(people.map((c) => c.name))
  // Only picks in which one of the named characters appears; strongest link first.
  const from = facts.sourceIds
    .filter((id) => people.some((c) => c.sourceIds.includes(id)))
    .flatMap((id) => catalog.byId.get(id)?.title ?? [])

  if (facts.reasonType === 'shared_characters' && who && from.length > 0) {
    const link = `You love ${listed(from.slice(0, 2))}. ${who} ${people.length > 1 ? 'are' : 'is'} in this one too.`
    return {
      reason: `Because you love ${from[0]}`,
      explanation: facts.scoringStrategy === 'content_similarity'
        ? `${link} It's not in our ratings yet, so we matched it by characters only.`
        : link,
    }
  }
  if (facts.reasonType === 'different_from_picks') {
    return {
      reason: 'Different characters from your favorites',
      explanation: 'It follows different characters from your favorites, and fans rate it high.',
    }
  }
  return {
    reason: 'A fan favorite',
    explanation: who ? `Fans rate this one high. It also has ${who}, from your favorites.` : 'Fans rate this one high.',
  }
}

/** One line about the picks themselves, e.g. "Comedy and action, on the light side". */
export function tasteSummary(picks: Film[], tone: number, catalog: Catalog): string {
  const count = (films: Film[], genre: string) => films.filter((f) => f.genres.includes(genre)).length
  // The genres most picks share. On a tie the rarer one says more: nearly every title is "Action".
  const genres = [...new Set(picks.flatMap((f) => f.genres))]
    .sort((a, b) => count(picks, b) - count(picks, a) || count(catalog.titles, a) - count(catalog.titles, b))
    .slice(0, 2)
    .map((g) => g.toLowerCase())
  const side = tone < 0.4 ? 'on the light side' : tone > 0.6 ? 'on the dark side' : 'between light and dark'
  const text = [listed(genres), side].filter(Boolean).join(', ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
