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

const details = {
  cast: [
    { name: 'Tony Stark', actor: 'Robert Downey Jr.', characterId: 'tony-stark', portraitUrl: '/artwork/portraits/1.jpg' },
    { name: 'Groot', actor: 'Vin Diesel', characterId: 'groot', portraitUrl: null },
  ],
  related: { basis: 'characters', titleIds: ['tt7', 'tt1', 'tt99'] },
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
  vi.stubGlobal('fetch', async (path: string, init?: RequestInit) => {
    if (init?.body && isOffline) throw new TypeError('offline')
    if (path === '/api/v1/titles/tt5') return Response.json(details)
    if (path === '/api/v1/titles/tt6') return Response.json({ cast: [], related: { basis: 'style', titleIds: ['tt7'] } })
    if (path.startsWith('/api/v1/titles/')) throw new TypeError('offline')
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

// ------------------------------------------------------------------ the page of a title
test('a title page shows its characters and the titles related to it, favorites included', async () => {
  await open('/title/tt5')
  const cast = (await screen.findByRole('heading', { name: 'Main characters' })).closest('section')!
  expect(within(cast).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Tony StarkRobert Downey Jr.', 'GGrootVin Diesel'])
  // A picture that does not load becomes the initials.
  fireEvent.error(cast.querySelector('img')!)
  expect(cast.querySelector('img')).toBeNull()
  expect(cast.textContent).toContain('TS')

  const related = screen.getByRole('heading', { name: 'Related titles' }).closest('section')!
  expect(within(related).getAllByRole('link').map((a) => a.getAttribute('href'))).toEqual(['/title/tt7', '/title/tt1'])
})

test('a title that shares no character says so, and shows no empty section', async () => {
  await open('/title/tt6')
  expect(await screen.findByRole('heading', { name: 'Similar in style' })).toBeTruthy()
  expect(screen.queryByRole('heading', { name: 'Main characters' })).toBeNull()
})

test('a title page works without its details', async () => {
  const logged = vi.spyOn(console, 'error').mockImplementation(() => {})
  await open('/title/tt8')
  await waitFor(() => expect(logged).toHaveBeenCalled())
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('Hotel')
  expect(screen.queryByRole('heading', { name: 'Related titles' })).toBeNull()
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

// ------------------------------------------------------------------ My library, Explore, search
const cards = () => within(screen.getByRole('main')).queryAllByRole('article').map((card) => within(card).getByRole('link').textContent)
const rated = (stars: number) => ({ mark: 'watched' as const, rating: { stars: stars as 5, at: 1 } })

test('the library searches, filters and sorts, and keeps it in the address', async () => {
  const { user, router } = await open('/library/watched', { Echo: rated(2), Golf: rated(5), Hotel: { mark: 'watched' } })
  await waitFor(() => expect(cards()).toHaveLength(6))
  await user.selectOptions(screen.getByRole('combobox', { name: 'Sort by' }), 'Highest rated')
  expect(cards().slice(0, 2)).toEqual(['Golf', 'Echo'])
  await user.selectOptions(screen.getByRole('combobox', { name: 'Show' }), 'unrated')
  expect(cards()).not.toContain('Golf')
  expect(router.state.location.search).toBe('?sort=rating-high&show=unrated')
  await user.click(screen.getByRole('button', { name: 'Show all' }))
  await user.type(screen.getByRole('searchbox', { name: 'Search Watched' }), 'ech')
  expect(cards()).toEqual(['Echo'])
  expect(screen.getByText('1 title for “ech”')).toBeTruthy()
})

test('a search with no result in the library leads to all titles', async () => {
  const { user } = await open('/library/watchlist', { Echo: { mark: 'watchlist' } })
  await user.type(await screen.findByRole('searchbox'), 'india')
  await user.click(screen.getByRole('link', { name: /Search all of Marvel/ }))
  await waitFor(() => expect(cards()).toEqual(['India']))
})

test('a rated title stays in "Not rated yet" until the list is chosen again', async () => {
  const { user } = await open('/library/watched?show=unrated', { Echo: { mark: 'watched' } })
  await user.click(await screen.findByRole('button', { name: 'Echo: Watched. Change' }))
  const slider = within(screen.getByRole('dialog')).getByRole('slider')
  fireEvent.change(slider, { target: { value: '4' } })
  fireEvent.keyDown(slider, { key: 'Enter' })
  expect(saved()[id('Echo')].rating?.stars).toBe(4)
  await user.click(screen.getByRole('button', { name: 'Close' }))
  expect(cards()).toContain('Echo')
})

test('Hide watched leaves out what was seen', async () => {
  const { user } = await open('/explore', { Echo: { mark: 'watched' }, Golf: { mark: 'watchlist' } })
  await user.click(await screen.findByRole('button', { name: 'Hide watched' }))
  expect(cards()).toEqual(['Delta', 'Foxtrot', 'Golf', 'Hotel', 'India'])
})

test('fast typing keeps every letter', async () => {
  await open('/explore')
  const field = (await screen.findByRole('searchbox')) as HTMLInputElement
  field.focus()
  // No pause between the letters: the address has not caught up yet.
  for (const text of ['e', 'ec', 'ech']) {
    fireEvent.change(field, { target: { value: text } })
    expect(field.value).toBe(text)
  }
  await waitFor(() => expect(cards()).toEqual(['Echo']))
  // Leaving the field in other ways: its text follows the list.
  fireEvent.click(screen.getByRole('button', { name: 'Show all' }))
  fireEvent.blur(field)
  await waitFor(() => expect(field.value).toBe(''))
})

test('when filters hide the match, the search does not claim that the title is missing', async () => {
  const { user } = await open('/explore?q=echo&show=unwatched', { Echo: { mark: 'watched' } })
  expect(await screen.findByText('No titles match these filters')).toBeTruthy()
  await user.click(screen.getByRole('button', { name: 'Hide watched' }))
  expect(cards()).toEqual(['Echo'])
})
