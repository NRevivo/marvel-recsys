import { useEffect, useMemo, useRef } from 'react'
import { useLocation, useSearchParams } from 'react-router'
import { FilmGrid } from '../../components/film/FilmGrid'
import { SearchNoResults } from '../../components/film/SearchNoResults'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { Chip } from '../../components/ui/Chip'
import { PageTitle } from '../../components/ui/PageTitle'
import { SearchField } from '../../components/ui/SearchField'
import { useCatalog } from '../../data/CatalogProvider'
import { usePageTitle } from '../../hooks/usePageTitle'
import type { Film } from '../../types'

const KINDS = [
  { value: null, label: 'All' },
  { value: 'film', label: 'Films' },
  { value: 'series', label: 'Series' },
] as const

/**
 * The whole catalog, films and series: search by title, filter by kind and genre. The search and
 * filters live in the address, so going back from a title finds them as they were.
 */
export function ExploreScreen() {
  usePageTitle('Explore')
  const catalog = useCatalog()
  /** The most common first. */
  const genres = useMemo(() => countGenres(catalog.titles), [catalog])
  const [params, setParams] = useSearchParams()
  const { key, state } = useLocation()
  const [query, kind, genre] = [params.get('q') ?? '', params.get('kind'), params.get('genre')]
  const searchRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (state?.focusSearch) searchRef.current?.querySelector('input')?.focus()
  }, [key, state])

  /** One step in the browser's history, however many letters are typed. */
  const filter = (change: Record<string, string | null>) =>
    setParams((current) => {
      const next = new URLSearchParams(current)
      Object.entries(change).forEach(([name, value]) => (value ? next.set(name, value) : next.delete(name)))
      return next
    }, { replace: true, preventScrollReset: true })

  const q = query.trim().toLowerCase()
  const found = catalog.titles.filter(
    (f) =>
      (!kind || f.kind === kind) &&
      (!genre || f.genres.includes(genre)) &&
      (!q || f.title.toLowerCase().includes(q)),
  )
  const kindLabel = kind === 'series' ? 'series' : kind === 'film' ? 'films' : 'titles'

  return (
    <>
      <MobileHeader title="Explore" variant="page" />
      <main className="mx-auto max-w-[1440px] px-5 pt-[76px] pb-32 md:px-14 md:pt-32 md:pb-20">
        <PageTitle title="Explore" subtitle={`${catalog.films.length} films · ${catalog.titles.length - catalog.films.length} series`} />

        <div ref={searchRef} className="mt-5 md:max-w-[480px]">
          <SearchField label="Search films and series" placeholder="Search films and series" value={query} onChange={(q) => filter({ q })} />
        </div>

        <div className="no-scrollbar -mx-5 mt-4 flex gap-2 overflow-x-auto px-5 md:mx-0 md:flex-wrap md:px-0" role="group" aria-label="Filter by kind and genre">
          {KINDS.map((k) => (
            <Chip key={k.label} selected={k.value === kind} onClick={() => filter({ kind: k.value })}>{k.label}</Chip>
          ))}
          <span aria-hidden="true" className="mx-1 w-px shrink-0 self-stretch bg-white/15" />
          {genres.map((g) => (
            <Chip key={g} selected={g === genre} onClick={() => filter({ genre: g === genre ? null : g })}>{g}</Chip>
          ))}
        </div>

        <div className="mt-6">
          {found.length > 0 ? (
            <FilmGrid films={found} />
          ) : q ? (
            <SearchNoResults query={query} onSuggest={(q) => filter({ q, kind: null, genre: null })} />
          ) : (
            <p className="mt-16 text-center text-[15px] text-white/60">No {genre ? `${genre.toLowerCase()} ` : ''}{kindLabel} yet.</p>
          )}
        </div>
      </main>
    </>
  )
}

function countGenres(films: Film[]) {
  const counts = new Map<string, number>()
  films.forEach((f) => f.genres.forEach((g) => counts.set(g, (counts.get(g) ?? 0) + 1)))
  // A genre that every title has ("Action") filters nothing.
  return [...counts.entries()].filter(([, n]) => n < films.length).sort((a, b) => b[1] - a[1]).map(([g]) => g)
}
