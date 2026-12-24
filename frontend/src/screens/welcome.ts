import { browserStorage } from '../data/libraryStorage'

/** Remembers that the visitor went past the welcome page, also without choosing anything. */
const KEY = 'welcomed'

export const isWelcomeDone = () => {
  try {
    return browserStorage()?.getItem(KEY) === 'yes'
  } catch {
    return false
  }
}

export const setWelcomeDone = (isDone: boolean) => {
  try {
    if (isDone) browserStorage()?.setItem(KEY, 'yes')
    else browserStorage()?.removeItem(KEY)
  } catch {
    // Storage is full: the welcome page just shows once more.
  }
}
