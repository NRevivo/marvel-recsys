import type { IconName } from '../components/ui/Icon'
import { isWatched, nextMark, type Action, type Mark } from './library'

/**
 * What a visitor can do with a title, by its place in the library. Every screen takes its words,
 * icons and actions from here, so a title never offers one thing in one place and another in the next.
 */
export type ToggleName = 'watchlist' | 'watched' | 'favorite' | 'notInterested'

interface ToggleText {
  /** The name of the state, for something that is on or can be switched. */
  state: string
  icon: IconName
  add: { action: Action; label: string }
  remove: { action: Action; label: string }
}

export const TOGGLES: Record<ToggleName, ToggleText> = {
  watchlist: {
    state: 'Watchlist',
    icon: 'bookmark',
    add: { action: 'addToWatchlist', label: 'Add to Watchlist' },
    remove: { action: 'removeFromWatchlist', label: 'Remove from Watchlist' },
  },
  watched: {
    state: 'Watched',
    icon: 'check',
    add: { action: 'markWatched', label: 'Mark as watched' },
    remove: { action: 'unmarkWatched', label: 'Remove from Watched' },
  },
  favorite: {
    state: 'Favorite',
    icon: 'heart',
    add: { action: 'addFavorite', label: 'Add to Favorites' },
    remove: { action: 'removeFavorite', label: 'Remove from Favorites' },
  },
  notInterested: {
    state: 'Not interested',
    icon: 'hide',
    add: { action: 'markNotInterested', label: 'Not interested' },
    remove: { action: 'clearNotInterested', label: 'Bring back' },
  },
}
const NAMES = Object.keys(TOGGLES) as ToggleName[]

export interface Toggle {
  name: ToggleName
  isOn: boolean
  action: Action
  /** What pressing it does, in words. */
  label: string
  /** False: it would change nothing, e.g. the Watchlist for a title that was already watched. */
  isAvailable: boolean
}

/** The four switches of a title, always in this order. */
export function togglesOf(mark: Mark | undefined): Toggle[] {
  return NAMES.map((name) => {
    const isOn = name === 'watched' ? isWatched(mark) : mark === name
    const { action, label } = TOGGLES[name][isOn ? 'remove' : 'add']
    return { name, isOn, action, label, isAvailable: nextMark(mark, action) !== mark }
  })
}

/** The most useful next step. A watched title has none: its stars and heart are the next step. */
export function leadOf(mark: Mark | undefined): Toggle | undefined {
  if (isWatched(mark)) return undefined
  const name: ToggleName = mark === 'watchlist' ? 'watched' : mark === 'notInterested' ? 'notInterested' : 'watchlist'
  return togglesOf(mark).find((toggle) => toggle.name === name)
}

/** From here on the heart is offered. It is never set by itself. */
export const LOVED_FROM = 4.5
