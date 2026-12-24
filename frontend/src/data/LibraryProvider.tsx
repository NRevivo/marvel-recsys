import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Film } from '../types'
import { applyAction, applyPatch, applyRating, describeChange, isWatched, type Action, type Library, type Mark, type Patch, type Stars } from './library'
import { browserStorage, LIBRARY_KEY, loadLibrary, saveLibrary } from './libraryStorage'

export interface Notice {
  /** New for every message, so that the same words twice still count as a new message. */
  id: number
  text: string
  /** Missing: nothing changed yet, the visitor only opened the stars. */
  undo?: Patch
  /** The message also has this title's stars. */
  ask?: Film
  /** It asks for a rating and has no answer yet, so it does not leave by itself. */
  isWaiting?: boolean
}

interface LibraryContextValue {
  library: Library
  markOf: (id: string) => Mark | undefined
  starsOf: (id: string) => Stars | undefined
  /**
   * quiet: no message, for screens where many titles are marked in a row.
   * askRating: a title that became watched is also asked about.
   */
  change: (film: Film, action: Action, options?: { quiet?: boolean; askRating?: boolean }) => void
  /** A rating also marks the title as watched. null removes the rating. */
  rate: (film: Film, stars: Stars | null) => void
  /** Opens the title's stars without leaving the page. */
  openRating: (film: Film) => void
  /** Puts earlier entries back without a message. */
  restore: (patch: Patch) => void
  clear: () => void
  notice: Notice | null
  closeNotice: () => void
  /** False: the browser refused to save, so the library lives only until the page closes. */
  isSaved: boolean
}

const LibraryContext = createContext<LibraryContextValue | null>(null)

/** The visitor's library: one source for every screen, saved on this device after each change. */
export function LibraryProvider({ children }: { children: ReactNode }) {
  const [store] = useState(browserStorage)
  const [library, setLibrary] = useState(() => loadLibrary(store, Date.now()))
  const [notice, setNotice] = useState<Notice | null>(null)
  const [isSaved, setIsSaved] = useState(store !== null)
  /** Always the latest library, so that two quick taps both count. */
  const latest = useRef(library)

  const commit = useCallback((next: Library) => {
    latest.current = next
    setLibrary(next)
    setIsSaved(saveLibrary(store, next))
  }, [store])

  // Another tab of this browser changed the library: follow it instead of overwriting it later.
  useEffect(() => {
    const follow = (event: StorageEvent) => {
      if (event.key !== LIBRARY_KEY && event.key !== null) return
      latest.current = loadLibrary(store, Date.now())
      setLibrary(latest.current)
      setNotice(null)
    }
    window.addEventListener('storage', follow)
    return () => window.removeEventListener('storage', follow)
  }, [store])

  const actions = useMemo(() => {
    let notices = 0
    const say = (message: Omit<Notice, 'id'>) => setNotice({ id: ++notices, ...message })
    /** Saves one title's change, with a message. */
    const tell = (film: Film, before: Library, next: Library, asks: boolean) => {
      commit(next)
      const id = ++notices
      const [from, to] = [before[film.id], next[film.id]]
      setNotice((shown) => {
        // The stars of this title are open: they stay.
        const isOpen = shown?.ask?.id === film.id && isWatched(to?.mark)
        return {
          id,
          text: describeChange(film.title, from, to),
          undo: { [film.id]: from },
          ask: asks || isOpen ? film : undefined,
          isWaiting: asks || (isOpen && shown.isWaiting && from?.rating === to?.rating),
        }
      })
    }
    return {
      change: (film: Film, action: Action, { quiet = false, askRating = false } = {}) => {
        const before = latest.current
        const next = applyAction(before, film.id, action, Date.now())
        if (next === before) return
        if (quiet) {
          commit(next)
          return setNotice(null)
        }
        tell(film, before, next, askRating && isWatched(next[film.id]?.mark) && !isWatched(before[film.id]?.mark))
      },
      rate: (film: Film, stars: Stars | null) => {
        const next = applyRating(latest.current, film.id, stars, Date.now())
        if (next !== latest.current) tell(film, latest.current, next, false)
      },
      openRating: (film: Film) => say({ text: film.title, ask: film, isWaiting: true }),
      restore: (patch: Patch) => {
        commit(applyPatch(latest.current, patch))
        setNotice(null)
      },
      clear: () => {
        const undo = { ...latest.current }
        commit({})
        say({ text: 'Your library is empty now', undo })
      },
      closeNotice: () => setNotice(null),
    }
  }, [commit])

  const value = useMemo(
    () => ({ library, markOf: (id: string) => library[id]?.mark, starsOf: (id: string) => library[id]?.rating?.stars, notice, isSaved, ...actions }),
    [library, notice, isSaved, actions],
  )
  return <LibraryContext value={value}>{children}</LibraryContext>
}

export function useLibrary() {
  const context = useContext(LibraryContext)
  if (!context) throw new Error('useLibrary needs a LibraryProvider above it')
  return context
}
