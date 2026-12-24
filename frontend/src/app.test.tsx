// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { routes } from './App'
import { CatalogProvider } from './data/CatalogProvider'
import type { Entry } from './data/library'
import { LibraryProvider } from './data/LibraryProvider'
import { facts, film, item } from './data/testing'

/** The whole app on a small catalog, with a stand-in for the API that ranks titles in catalog order. */
const names = ['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot', 'Golf', 'Hotel', 'India']
const catalog = names.map((title, i) => film(`tt${i + 1}`, { title }))
const FAVORITES = ['tt1', 'tt2', 'tt3']
const id = (title: string) => `tt${names.indexOf(title) + 1}`

const answer = ({ picks, hidden }: { picks: string[]; hidden: string[] }) => {
  const left = catalog.filter((f) => !picks.includes(f.id) && !hidden.includes(f.id))
  const items = left.map((f, i) => ({ ...item(f.id, i + 1, facts('shared_characters', { Logan: [picks[0]] })), film: f }))
  return {
    modelVersion: 't', scenario: 'rated_only', hero: items[0] ?? null, heroStrategy: 'related_to_picks', hiddenSections: [], taste: { tone: 0.5 },
    sections: items.length > 1 ? [{ id: 'because_you_liked', items: items.slice(1) }] : [],
  }
}

let isOffline = false
beforeEach(() => {
  isOffline = false
  localStorage.clear()
  vi.stubGlobal('scrollTo', () => {})
  vi.stubGlobal('matchMedia', () => ({ matches: false }))
  Element.prototype.scrollTo = () => {}
  // jsdom has no modal dialogs; the browser's own part (Escape, focus inside) is checked in a browser.
  HTMLDialogElement.prototype.showModal = function () { this.open = true }
  HTMLDialogElement.prototype.close = function () { this.open = false }
  vi.stubGlobal('fetch', async (_: string, init?: RequestInit) => {
    if (init?.body && isOffline) throw new TypeError('offline')
    return Response.json(init?.body ? answer(JSON.parse(String(init.body))) : { usesTmdb: false, items: catalog })
  })
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const saved = (): Record<string, Entry> => JSON.parse(localStorage.getItem('library-v2') ?? '{"titles":{}}').titles

async function open(path: string, more: Record<string, Partial<Entry>> = {}) {
  const titles = Object.fromEntries([
    ...FAVORITES.map((f, i) => [f, { mark: 'favorite', at: 100 + i }]),
    ...Object.entries(more).map(([title, entry], i) => [id(title), { at: 50 + i, ...entry }]),
  ])
  localStorage.setItem('library-v2', JSON.stringify({ version: 2, titles }))
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(<CatalogProvider><LibraryProvider><RouterProvider router={router} /></LibraryProvider></CatalogProvider>)
  await screen.findByRole('main')
  return { user: userEvent.setup(), router }
}
const hero = () => screen.getByRole('region', { name: 'Top recommendation' })
const heroTitle = () => within(hero()).getByRole('heading', { level: 1 }).textContent
const inHero = (name: string | RegExp) => within(hero()).getByRole('button', { name })
const settle = () => act(() => new Promise((done) => setTimeout(done, 30)))

// ------------------------------------------------------------------ the same everywhere
const STATES: [string, Partial<Entry>, string][] = [
  ['Watchlist', { mark: 'watchlist' }, 'Watchlist'],
  ['Watched', { mark: 'watched' }, 'Watched'],
  ['Favorite', { mark: 'favorite' }, 'Favorite'],
  ['Not interested', { mark: 'notInterested' }, 'Not interested'],
]
const PLACES: Record<string, string[]> = {
  Watchlist: ['/explore', '/library/watchlist'],
  Watched: ['/explore', '/library/watched'],
  Favorite: ['/explore', '/library/favorites', '/library/watched'],
  'Not interested': ['/explore', '/library/not-interested'],
}
for (const [state, entry, label] of STATES) {
  test(`${state}: every place shows the same state and opens the same panel`, async () => {
    const seen = new Set<string>()
    for (const place of PLACES[state]) {
      const { user } = await open(place, { Echo: entry })
      await user.click(await screen.findByRole('button', { name: `Echo: ${label}. Change` }))
      const panel = screen.getByRole('dialog', { name: 'Echo' })
      const switches = within(panel).getAllByRole('button').filter((b) => b.hasAttribute('aria-pressed'))
      seen.add(switches.map((b) => `${b.textContent}|${b.getAttribute('aria-pressed')}|${(b as HTMLButtonElement).disabled}`).join('; '))
      expect(within(panel).getByRole('slider', { name: 'Your rating for Echo' })).toBeTruthy()
      cleanup()
    }
    expect(seen.size).toBe(1)
  })
}

test('recommended cards have the same button and panel', async () => {
  const { user } = await open('/')
  await user.click(await screen.findByRole('button', { name: 'Golf: not in your library. Change' }))
  await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Watchlist' }))
  expect(saved()[id('Golf')].mark).toBe('watchlist')
  // The card stays on its shelf, with the new state.
  expect(screen.getByRole('button', { name: 'Golf: Watchlist. Change', hidden: true })).toBeTruthy()
})

// ------------------------------------------------------------------ the main recommendation
test('the main title stays through every answer, and moves on only when asked', async () => {
  const { user } = await open('/')
  await waitFor(() => expect(heroTitle()).toBe('Delta'))
  await settle()

  await user.click(inHero('Mark as watched'))
  await settle()
  expect(heroTitle()).toBe('Delta')

  fireEvent.change(within(hero()).getByRole('slider'), { target: { value: '4.5' } })
  fireEvent.keyDown(within(hero()).getByRole('slider'), { key: 'Enter' })
  expect(saved()[id('Delta')]).toMatchObject({ mark: 'watched', rating: { stars: 4.5 } })
  expect(heroTitle()).toBe('Delta')

  // High stars offer the heart; they never set it.
  await user.click(inHero('Add to Favorites'))
  await settle()
  expect(saved()[id('Delta')]).toMatchObject({ mark: 'favorite', rating: { stars: 4.5 } })
  expect(heroTitle()).toBe('Delta')

  await user.click(inHero('Next pick'))
  await waitFor(() => expect(heroTitle()).toBe('Echo'))
  expect(document.activeElement?.textContent).toBe('Echo')
})

for (const [button, mark] of [['Add to Watchlist', 'watchlist'], ['Not interested', 'notInterested'], ['Favorite', 'favorite']] as const) {
  test(`${button} on the main title keeps it, and Undo brings its buttons back`, async () => {
    const { user } = await open('/')
    await waitFor(() => expect(heroTitle()).toBe('Delta'))
    await settle()
    await user.click(inHero(button))
    await settle()
    expect(saved()[id('Delta')].mark).toBe(mark)
    expect([heroTitle(), Boolean(inHero('Next pick'))]).toEqual(['Delta', true])
    await user.click(screen.getByRole('button', { name: 'Undo' }))
    await settle()
    expect(saved()[id('Delta')]).toBeUndefined()
    expect(heroTitle()).toBe('Delta')
    expect(inHero('Add to Watchlist')).toBeTruthy()
  })
}

test('without a connection an answer is kept and the title stays', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  const { user } = await open('/')
  await waitFor(() => expect(heroTitle()).toBe('Delta'))
  await settle()
  isOffline = true
  await user.click(inHero('Favorite'))
  await settle()
  expect(heroTitle()).toBe('Delta')
  expect(saved()[id('Delta')].mark).toBe('favorite')
})

test('the last title can still be rated before the page says there is nothing left', async () => {
  const others = Object.fromEntries(names.slice(4).map((name) => [name, { mark: 'watched' as const }]))
  const { user } = await open('/', others)
  await waitFor(() => expect(heroTitle()).toBe('Delta'))
  await settle()
  await user.click(inHero('Mark as watched'))
  await settle()
  expect(heroTitle()).toBe('Delta')
  await user.click(inHero('Next pick'))
  expect(await screen.findByText("You've been through everything")).toBeTruthy()
})

test('a double click does not skip the title', async () => {
  const { user } = await open('/')
  await waitFor(() => expect(heroTitle()).toBe('Delta'))
  await settle()
  await user.dblClick(inHero('Add to Watchlist'))
  await settle()
  expect([heroTitle(), saved()[id('Delta')].mark]).toEqual(['Delta', 'watchlist'])
})

test('after an answer from the keyboard the focus stays on the main button', async () => {
  const { user } = await open('/')
  await waitFor(() => expect(heroTitle()).toBe('Delta'))
  await settle()
  inHero('Add to Watchlist').focus()
  await user.keyboard('{Enter}')
  await settle()
  expect(document.activeElement).toBe(inHero('Next pick'))
})

// ------------------------------------------------------------------ in sync, and Undo
test('an answer in one place shows in the others', async () => {
  const { user, router } = await open('/title/tt5', { Echo: { mark: 'watchlist' } })
  await user.click(await screen.findByRole('button', { name: 'Mark as watched' }))
  await act(() => router.navigate('/explore'))
  expect(await screen.findByRole('button', { name: 'Echo: Watched. Change' })).toBeTruthy()
  await act(() => router.navigate('/library/watched'))
  expect(await screen.findByRole('button', { name: 'Echo: Watched. Change' })).toBeTruthy()
  await act(() => router.navigate('/library/watchlist'))
  expect(screen.queryByRole('button', { name: /^Echo:/ })).toBeNull()
})

test('Undo inside the panel brings a rating back, also when the card left its list', async () => {
  const before = { mark: 'watched' as const, at: 70, rating: { stars: 4 as const, at: 60 } }
  const { user } = await open('/library/watched', { Echo: before })
  await user.click(await screen.findByRole('button', { name: 'Echo: Watched. Change' }))
  const panel = screen.getByRole('dialog', { name: 'Echo' })
  await user.click(within(panel).getByRole('button', { name: 'Watched' }))
  expect(saved()[id('Echo')]).toBeUndefined()
  await user.click(within(panel).getByRole('button', { name: 'Undo' }))
  expect(saved()[id('Echo')]).toEqual(before)
})

test('marking a Watchlist title as watched offers its stars', async () => {
  const { user } = await open('/library/watchlist', { Echo: { mark: 'watchlist' } })
  await user.click(await screen.findByRole('button', { name: 'Mark as watched, Echo' }))
  await user.click(screen.getByRole('button', { name: 'Rate it' }))
  expect(screen.getByRole('dialog', { name: 'Echo' })).toBeTruthy()
})

test('the panel closes with Escape and gives the focus back to its button', async () => {
  const { user } = await open('/explore')
  const button = await screen.findByRole('button', { name: 'Echo: not in your library. Change' })
  button.focus()
  await user.keyboard('{Enter}')
  fireEvent(screen.getByRole('dialog'), new Event('cancel', { cancelable: true }))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(document.activeElement).toBe(button)
})
