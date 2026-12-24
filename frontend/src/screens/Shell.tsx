import { useEffect, useMemo, useRef } from 'react'
import { Navigate, Outlet, useLocation, useMatch, useOutletContext } from 'react-router'
import { TabBar } from '../components/layout/TabBar'
import { TopNav } from '../components/layout/TopNav'
import { useCatalog } from '../data/CatalogProvider'
import { idsIn } from '../data/library'
import { useLibrary } from '../data/LibraryProvider'
import { useForYouFeed } from '../hooks/useForYouFeed'
import type { FeedState, Film } from '../types'
import { isWelcomeDone } from './welcome'

const NEEDED_FAVORITES = 3
/** Previewing a state (?state=...) uses demo favorites and leaves the library alone. */
const isPreview = new URLSearchParams(window.location.search).has('state')
const DEMO_FAVORITES = ['tt2015381', 'tt0478970', 'tt1431045'] // Guardians, Ant-Man, Deadpool

export interface ShellContext {
  state: FeedState
  retry: () => void
  /** False while recommendations for the latest answers are on their way. */
  isSettled: boolean
  favorites: Film[]
  neededFavorites: number
  /** Every title with a mark: nothing here is recommended. */
  inLibrary: ReadonlySet<string>
}

export const useShell = () => useOutletContext<ShellContext>()

/** Around every page of the app: the navigation, and the recommendations the pages share. */
export function Shell() {
  const { byId } = useCatalog()
  const { library } = useLibrary()
  const { pathname } = useLocation()
  // Pages with their own back button leave the bottom of the phone's screen to their content.
  const isInnerPage = [useMatch('/title/:id'), useMatch('/profile')].some(Boolean)

  const favoriteIds = useMemo(() => (isPreview ? DEMO_FAVORITES : idsIn(library, 'favorites')), [library])
  const inLibrary = useMemo(() => new Set(isPreview ? DEMO_FAVORITES : Object.keys(library)), [library])
  const hidden = useMemo(() => [...inLibrary].filter((id) => !favoriteIds.includes(id)), [inLibrary, favoriteIds])
  const favorites = useMemo(() => favoriteIds.flatMap((id) => byId.get(id) ?? []), [favoriteIds, byId])
  const { state, retry, isSettled } = useForYouFeed(favoriteIds, hidden, favorites.length >= NEEDED_FAVORITES)

  // A new page starts at its top for keyboards and screen readers too.
  const content = useRef<HTMLDivElement>(null)
  const section = pathname.startsWith('/library') ? '/library' : pathname
  const lastSection = useRef(section)
  useEffect(() => {
    if (lastSection.current !== section) content.current?.focus({ preventScroll: true })
    lastSection.current = section
  }, [section])

  if (pathname === '/' && !isPreview && Object.keys(library).length === 0 && !isWelcomeDone()) {
    return <Navigate to="/welcome" replace />
  }
  const context: ShellContext = { state, retry, isSettled, favorites, neededFavorites: NEEDED_FAVORITES, inLibrary }
  return (
    <div className="relative min-h-dvh">
      <TopNav />
      <div ref={content} id="content" tabIndex={-1} key={section} className="animate-[fade-in_0.25s] outline-none">
        <Outlet context={context} />
      </div>
      {!isInnerPage && <TabBar />}
    </div>
  )
}
