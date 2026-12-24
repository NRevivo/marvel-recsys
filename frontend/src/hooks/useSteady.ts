import { useCallback, useEffect, useState } from 'react'

/**
 * Keeps a page as it was first shown, while the data behind it moves on. A recommendation stays on
 * screen after an answer, with its new state, until `release` lets the latest page in.
 *
 * `isSettled`: the live value is the final one for now, not a stand-in while a request is on its way.
 */
export function useSteady<T>(live: T | undefined, isSettled: boolean): [T | undefined, () => void] {
  const [kept, setKept] = useState<T>()
  useEffect(() => {
    if (kept === undefined && live !== undefined && isSettled) setKept(live)
  }, [kept, live, isSettled])
  const release = useCallback(() => setKept(undefined), [])
  return [kept ?? live, release]
}
