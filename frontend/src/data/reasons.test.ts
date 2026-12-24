import { expect, test } from 'vitest'
import { toCatalog } from './catalog'
import { describe, listed, tasteSummary } from './reasons'
import { facts, film } from './testing'

const x2 = film('tt1', { title: 'X2', genres: ['Action', 'Sci-Fi'] })
const antMan = film('tt2', { title: 'Ant-Man', genres: ['Action', 'Comedy'] })
const deadpool = film('tt3', { title: 'Deadpool', genres: ['Action', 'Comedy'] })
const catalog = toCatalog({ usesTmdb: false, items: [x2, antMan, deadpool, film('tt4'), film('tt5', { genres: ['Action', 'Sci-Fi'] })] })

test('lists words as a sentence does', () => {
  expect([[], ['a'], ['a', 'b'], ['a', 'b', 'c']].map(listed)).toEqual(['', 'a', 'a and b', 'a, b and c'])
})

test('one shared character from one pick', () => {
  expect(describe(facts('shared_characters', { Logan: ['tt1'] }), catalog)).toEqual({
    reason: 'Because you picked X2',
    explanation: 'You picked X2. Logan is in this one too.',
  })
})

test('names at most two characters, and only the picks they are in', () => {
  const { explanation } = describe(
    facts('shared_characters', { 'Scott Lang': ['tt2'], Deadpool: ['tt3'], Logan: ['tt1'] }, { sourceIds: ['tt1', 'tt2', 'tt3'] }),
    catalog,
  )
  expect(explanation).toBe('You picked Ant-Man and Deadpool. Scott Lang and Deadpool are in this one too.')
})

test('does not name a mantle next to the person who carries it', () => {
  const { explanation } = describe(facts('shared_characters', { 'Spider-Man': ['tt1'], 'Peter Parker': ['tt1'] }), catalog)
  expect(explanation).toBe('You picked X2. Peter Parker is in this one too.')
  // Without a person who carries it, the mantle is the best name there is.
  expect(describe(facts('shared_characters', { 'Spider-Man': ['tt1'], Thor: ['tt1'] }), catalog).explanation).toContain('Spider-Man and Thor')
})

test('says when a title was matched without ratings', () => {
  const unrated = facts('shared_characters', { Logan: ['tt1'] }, { scoringStrategy: 'content_similarity' })
  expect(describe(unrated, catalog).explanation).toMatch(/not in our ratings yet/)
})

test('titles without a personal reason do not claim one', () => {
  expect(describe(facts('fan_favorite'), catalog)).toEqual({ reason: 'A fan favorite', explanation: 'Fans rate this one high.' })
  expect(describe(facts('different_from_picks'), catalog).explanation).not.toMatch(/you picked/i)
  expect(describe(facts('fan_favorite', { Logan: ['tt1'] }), catalog).explanation).toBe('Fans rate this one high. It also has Logan, from your picks.')
})

test('taste names the shared genres, and on a tie the rarer one', () => {
  expect(tasteSummary([antMan, deadpool, x2], 0.3, catalog)).toBe('Action and comedy, on the light side')
  expect(tasteSummary([antMan], 0.9, catalog)).toBe('Comedy and action, on the dark side')
  expect(tasteSummary([], 0.5, catalog)).toBe('Between light and dark')
})
