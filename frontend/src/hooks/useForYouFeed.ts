import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getRecommendations } from '../api/client'
import { useCatalog } from '../data/CatalogProvider'
import { toFeed } from '../data/feed'
import type { FeedState } from '../types'

/** One title of the personal shelf becomes the top pick, which leaves five to scroll. */
const SHELF_SIZE = 6

/** Lets you preview every screen state: add ?state=loading|error|empty to the URL. */
const preview = new URLSearchParams(window.location.search).get('state')

/**
 * The For you page for these picks. `hidden` titles (answered ones) are never recommended.
 *
 * New picks show the loading state. A new answer does not: the page on screen stays until the new
 * one arrives, and also when that request fails.
 */
export function useForYouFeed(picks: string[], hidden: string[]) {
  const catalog = useCatalog()
  const [state, setState] = useState<FeedState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  // One string per request, so that a new array with the same ids does not ask again.
  const request = useMemo(() => {
    const known = (ids: string[]) => ids.filter((id) => catalog.byId.has(id))
    const picked = known(picks)
    // The API refuses a title that is both; a pick wins.
    return JSON.stringify({ picks: picked, hidden: known(hidden).filter((id) => !picked.includes(id)) })
  }, [picks, hidden, catalog])

  /** The picks and attempt that the page on screen was loaded for. */
  const shown = useRef<string | null>(null)

  useEffect(() => {
    const body = JSON.parse(request) as { picks: string[]; hidden: string[] }
    const key = JSON.stringify([body.picks, attempt])
    const isRefresh = shown.current === key
    if (!isRefresh) setState({ status: 'loading' })
    if (preview === 'loading') return
    if (preview === 'error' || preview === 'empty') return setState({ status: preview })

    const controller = new AbortController()
    getRecommendations({ ...body, shelfSize: SHELF_SIZE }, controller.signal)
      .then((page) => {
        const feed = toFeed(page, body.picks, catalog)
        shown.current = key
        setState(feed ? { status: 'ready', feed } : { status: 'empty' })
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        console.error(error)
        if (!isRefresh) setState({ status: 'error' })
      })
    return () => controller.abort()
  }, [request, catalog, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return { state, retry }
}
