import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Film } from '../types'
import { applyAction, applyPatch, describeChange, type Action, type Library, type Mark, type Patch } from './library'
import { browserStorage, LIBRARY_KEY, loadLibrary, saveLibrary } from './libraryStorage'

export interface Notice {
  /** New for every message, so that the same words twice still count as a new message. */
  id: number
  text: string
  undo: Patch
  /** Set after "Mark as watched": the next useful question is whether the visitor loved it. */
  canLove?: Film
}

interface LibraryContextValue {
  library: Library
  markOf: (id: string) => Mark | undefined
  /** quiet: no message, for screens where many titles are marked in a row. */
  change: (film: Film, action: Action, options?: { quiet?: boolean }) => void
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
    return {
      change: (film: Film, action: Action, { quiet = false } = {}) => {
        const before = latest.current
        const next = applyAction(before, film.id, action, Date.now())
        if (next === before) return
        commit(next)
        if (quiet) return setNotice(null)
        const mark = next[film.id]?.mark
        say({
          text: describeChange(film.title, before[film.id]?.mark, mark),
          undo: { [film.id]: before[film.id] },
          canLove: action === 'markWatched' && mark === 'watched' ? film : undefined,
        })
      },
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
    () => ({ library, markOf: (id: string) => library[id]?.mark, notice, isSaved, ...actions }),
    [library, notice, isSaved, actions],
  )
  return <LibraryContext value={value}>{children}</LibraryContext>
}

export function useLibrary() {
  const context = useContext(LibraryContext)
  if (!context) throw new Error('useLibrary needs a LibraryProvider above it')
  return context
}
