import { useEffect, useMemo, useRef } from 'react'
import { useLocation } from 'react-router'
import { Backdrop } from '../../components/film/Backdrop'
import { SearchNoResults } from '../../components/film/SearchNoResults'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { ListStatus, ListTools } from '../../components/title/ListTools'
import { TitleGrid } from '../../components/title/TitleGrid'
import { Chip } from '../../components/ui/Chip'
import { Select } from '../../components/ui/Select'
import { useCatalog } from '../../data/CatalogProvider'
import { isFiltered } from '../../data/listing'
import { useListing } from '../../hooks/useListing'
import { usePageTitle } from '../../hooks/usePageTitle'
import type { Film } from '../../types'

const KINDS = [
  { value: 'all', label: 'Films and series' },
  { value: 'film', label: 'Films' },
  { value: 'series', label: 'Series' },
] as const

/**
 * The whole catalog and its search. The search and filters live in the address, so going back from
 * a title finds them as they were.
 */
export function ExploreScreen() {
  usePageTitle('Explore')
  const { titles, films } = useCatalog()
  const { listing, shown, choose, clear } = useListing(titles)
  const genres = useMemo(() => [{ value: 'all', label: 'All genres' }, ...countGenres(titles).map((g) => ({ value: g, label: g }))], [titles])
  const { key, state } = useLocation()
  const page = useRef<HTMLElement>(null)

  useEffect(() => {
    if (state?.focusSearch) page.current?.querySelector('input')?.focus()
  }, [key, state])

  const isUnwatched = listing.show === 'unwatched'
  return (
    <>
      <MobileHeader title="Explore" variant="page" />
      <Backdrop film={titles[0]} />
      <main ref={page} className="relative mx-auto max-w-[1440px] px-5 pt-4 pb-32 md:px-14 md:pt-24 md:pb-20">
        <h1 className="m-0 flex h-11 items-center text-[28px] font-bold tracking-[-0.025em] md:text-[32px]">Explore</h1>
        <div className="mt-3 md:mt-4">
          <ListTools listing={listing} choose={choose} searchLabel="Search films and series" defaultSort="Most popular">
            <Select label="Kind" value={listing.kind ?? 'all'} options={KINDS} isSet={Boolean(listing.kind)} onChange={(kind) => choose({ kind: kind === 'all' ? null : kind })} />
            <Select label="Genre" value={listing.genre ?? 'all'} options={genres} isSet={Boolean(listing.genre)} onChange={(genre) => choose({ genre: genre === 'all' ? null : genre })} />
            <Chip selected={isUnwatched} onClick={() => choose({ show: isUnwatched ? null : 'unwatched' })}>Hide watched</Chip>
          </ListTools>
        </div>
        <ListStatus listing={listing} count={shown.length} onClear={clear}>{films.length} films · {titles.length - films.length} series</ListStatus>
        {shown.length > 0 ? (
          <TitleGrid films={shown} />
        ) : listing.q.trim() && !isFiltered({ ...listing, q: '' }) ? (
          <SearchNoResults query={listing.q} onSuggest={(q) => choose({ q, kind: null, genre: null, show: null })} />
        ) : (
          <p className="mt-14 text-center text-[17px] font-semibold">No titles match these filters</p>
        )}
      </main>
    </>
  )
}

/** The most common first. */
function countGenres(films: Film[]) {
  const counts = new Map<string, number>()
  films.forEach((f) => f.genres.forEach((g) => counts.set(g, (counts.get(g) ?? 0) + 1)))
  // A genre that every title has ("Action") filters nothing.
  return [...counts.entries()].filter(([, n]) => n < films.length).sort((a, b) => b[1] - a[1]).map(([g]) => g)
}
