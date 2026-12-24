import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getRecommendations } from '../api/client'
import { useCatalog } from '../data/CatalogProvider'
import { toFeed } from '../data/feed'
import type { FeedState, ForYouFeed } from '../types'

/** One title of the personal shelf becomes the top pick, which leaves five to scroll. */
const SHELF_SIZE = 6

/** Lets you preview every screen state: add ?state=loading|error|empty to the URL. */
const preview = new URLSearchParams(window.location.search).get('state')

/**
 * The For you page for these favorites. `hidden` titles (the rest of the library) are never
 * recommended.
 *
 * The page on screen stays until the new one arrives. When a request fails, it stays only if the
 * favorites are the same: its reasons would be about other favorites.
 */
export function useForYouFeed(favorites: string[], hidden: string[], isActive: boolean) {
  const catalog = useCatalog()
  const [state, setState] = useState<FeedState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  /** The last request that got its answer, or failed. */
  const [settled, setSettled] = useState<string | null>(null)

  // One string per request: the same ids in another order do not ask again.
  const request = useMemo(() => {
    const known = (ids: string[]) => ids.filter((id) => catalog.byId.has(id)).sort()
    return JSON.stringify({ picks: known(favorites), hidden: known(hidden) })
  }, [favorites, hidden, catalog])

  /** The favorites that the page on screen was made for. */
  const shownFor = useRef<string | null>(null)

  useEffect(() => {
    if (!isActive || preview === 'loading') return
    if (preview === 'error' || preview === 'empty') return setState({ status: preview })

    const body = JSON.parse(request) as { picks: string[]; hidden: string[] }
    const madeFor = body.picks.join()
    const isSame = shownFor.current === madeFor
    const controller = new AbortController()
    getRecommendations({ ...body, shelfSize: SHELF_SIZE }, controller.signal)
      .then((page) => {
        const feed = toFeed(page, body.picks, catalog)
        shownFor.current = madeFor
        setSettled(request)
        setState((old) => {
          if (!feed) return { status: 'empty' }
          const earlier = isSame && old.status === 'ready' ? old.seen : []
          return { status: 'ready', feed, seen: new Map([...earlier, ...recommendations(feed)]) }
        })
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        console.error(error)
        setSettled(request)
        if (!isSame) setState({ status: 'error' })
      })
    return () => controller.abort()
  }, [request, catalog, attempt, isActive])

  const retry = useCallback(() => {
    setState({ status: 'loading' })
    setAttempt((n) => n + 1)
  }, [])
  /** False while the page for the latest favorites and library is on its way. */
  const isSettled = preview !== null || settled === request
  return { state, retry, isSettled }
}

const recommendations = (feed: ForYouFeed) =>
  [feed.hero, ...feed.shelves.flatMap((s) => s.items)].map((rec) => [rec.film.id, rec] as const)
