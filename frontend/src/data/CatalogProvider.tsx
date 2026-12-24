import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { getCatalog } from '../api/client'
import { toCatalog, type Catalog } from './catalog'

type CatalogState = { status: 'loading' } | { status: 'error' } | { status: 'ready'; catalog: Catalog }

const CatalogContext = createContext<{ state: CatalogState; retry: () => void } | null>(null)

/** Loads the catalog from the API once, when the app opens, and shares it with every screen. */
export function CatalogProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<CatalogState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setState({ status: 'loading' })
    getCatalog(controller.signal)
      .then((body) => setState({ status: 'ready', catalog: toCatalog(body) }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        console.error(error)
        setState({ status: 'error' })
      })
    return () => controller.abort()
  }, [attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  return <CatalogContext value={{ state, retry }}>{children}</CatalogContext>
}

/** For screens that must work before the catalog is here. */
export function useCatalogState() {
  const context = useContext(CatalogContext)
  if (!context) throw new Error('useCatalogState needs a CatalogProvider above it')
  return context
}

/** For everything inside CatalogGate, where the catalog is always loaded. */
export function useCatalog(): Catalog {
  const { state } = useCatalogState()
  if (state.status !== 'ready') throw new Error('useCatalog needs a CatalogGate above it')
  return state.catalog
}
