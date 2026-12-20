import { useCallback, useEffect, useState } from 'react'
import { fetchForYou } from '../data/api'
import type { FeedState } from '../types'

/** Loads the For you feed for the given picks and exposes loading / error / empty / ready. */
export function useForYouFeed(picks: string[]) {
  const [state, setState] = useState<FeedState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const picksKey = picks.join(',')

  useEffect(() => {
    let cancelled = false
    setState({ status: 'loading' })
    fetchForYou(picksKey.split(','))
      .then((feed) => {
        if (!cancelled) setState(feed ? { status: 'ready', feed } : { status: 'empty' })
      })
      .catch(() => {
        if (!cancelled) setState({ status: 'error' })
      })
    return () => {
      cancelled = true
    }
  }, [picksKey, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return { state, retry }
}
