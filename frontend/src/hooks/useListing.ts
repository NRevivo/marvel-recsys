import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router'
import { useLibrary } from '../data/LibraryProvider'
import { arrange, readListing } from '../data/listing'
import type { Library } from '../data/library'
import type { Film } from '../types'

/** A list of titles with its search, filters and order, which live in the page's address. */
export function useListing(films: Film[]) {
  const { library } = useLibrary()
  const [params, setParams] = useSearchParams()
  const [chosenIn, setChosenIn] = useState<Library>(library)
  const listing = useMemo(() => readListing(params), [params])
  const shown = useMemo(() => arrange(films, listing, chosenIn), [films, listing, chosenIn])

  /** One step in the browser's history, however many letters are typed. */
  const choose = (change: Record<string, string | null>) => {
    setChosenIn(library)
    setParams((current) => {
      const next = new URLSearchParams(current)
      Object.entries(change).forEach(([name, value]) => (value ? next.set(name, value) : next.delete(name)))
      return next
    }, { replace: true, preventScrollReset: true })
  }
  const clear = () => choose({ q: null, kind: null, genre: null, show: null })
  return { listing, shown, choose, clear }
}
