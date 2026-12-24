import { useEffect } from 'react'

const APP = 'Marvel picks'

/** The name of the page in the browser's tab and history. */
export function usePageTitle(title?: string) {
  useEffect(() => {
    document.title = title ? `${title} · ${APP}` : APP
  }, [title])
}
