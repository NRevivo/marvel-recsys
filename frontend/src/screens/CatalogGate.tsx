import type { ReactNode } from 'react'
import { useCatalogState } from '../data/CatalogProvider'
import { ServerError } from './ServerError'

interface CatalogGateProps {
  /** Placeholder in the shape of the screen that is coming. */
  loading: ReactNode
  children: ReactNode
}

/** Shows a screen once the catalog is loaded; until then its placeholder, or the error screen. */
export function CatalogGate({ loading, children }: CatalogGateProps) {
  const { state, retry } = useCatalogState()
  if (state.status === 'loading') return loading
  if (state.status === 'error') return <ServerError onRetry={retry} />
  return children
}
