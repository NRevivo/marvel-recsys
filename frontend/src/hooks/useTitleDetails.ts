import { useEffect, useState } from 'react'
import { getTitleDetails, type Schemas } from '../api/client'

/**
 * What the page of one title adds to the catalog. Undefined while it loads and when it fails: the
 * page is complete without it, so it shows no spinner and no error.
 */
export function useTitleDetails(id: string) {
  const [details, setDetails] = useState<Schemas['TitleDetails']>()

  useEffect(() => {
    const controller = new AbortController()
    getTitleDetails(id, controller.signal)
      .then(setDetails)
      .catch((error: unknown) => {
        if (!controller.signal.aborted) console.error(error)
      })
    return () => controller.abort()
  }, [id])

  return details
}
