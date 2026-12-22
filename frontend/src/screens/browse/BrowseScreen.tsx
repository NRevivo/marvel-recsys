import { useEffect, useRef, useState } from 'react'
import { FilmGrid } from '../../components/film/FilmGrid'
import { SearchNoResults } from '../../components/film/SearchNoResults'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { Chip } from '../../components/ui/Chip'
import { PageTitle } from '../../components/ui/PageTitle'
import { SearchField } from '../../components/ui/SearchField'
import { catalog } from '../../data/catalog'
import type { Film } from '../../types'

const ALL = 'All'
const KINDS = [
  { value: ALL, label: 'All' },
  { value: 'film', label: 'Films' },
  { value: 'series', label: 'Series' },
] as const
/** Genres in the order they appear most, so the common ones come first. */
const GENRES = countGenres(catalog)
const FILM_COUNT = catalog.filter((f) => f.kind === 'film').length
const SERIES_COUNT = catalog.length - FILM_COUNT

interface BrowseScreenProps {
  /** Changes every time the search button is pressed, to focus the field. */
  focusSearchKey: number
  onOpen: (film: Film) => void
  onProfile: () => void
}

/** The whole catalog, films and series: search by title, filter by kind and genre. */
export function BrowseScreen({ focusSearchKey, onOpen, onProfile }: BrowseScreenProps) {
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState<string>(ALL)
  const [genre, setGenre] = useState<string | null>(null)
  const searchRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (focusSearchKey > 0) searchRef.current?.querySelector('input')?.focus()
  }, [focusSearchKey])

  const q = query.trim().toLowerCase()
  const films = catalog.filter(
    (f) =>
      (kind === ALL || f.kind === kind) &&
      (!genre || f.genres.includes(genre)) &&
      (!q || f.title.toLowerCase().includes(q)),
  )
  const kindLabel = kind === 'series' ? 'series' : kind === 'film' ? 'films' : 'titles'

  return (
    <>
      <MobileHeader title="Browse" variant="page" onProfile={onProfile} />
      <main className="mx-auto max-w-[1440px] px-5 pt-[76px] pb-32 md:px-14 md:pt-32 md:pb-20">
        <PageTitle title="Browse" subtitle={`${FILM_COUNT} films · ${SERIES_COUNT} series`} />

        <div ref={searchRef} className="mt-5 md:max-w-[480px]">
          <SearchField label="Search films and series" placeholder="Search films and series" value={query} onChange={setQuery} />
        </div>

        <div className="no-scrollbar -mx-5 mt-4 flex gap-2 overflow-x-auto px-5 md:mx-0 md:flex-wrap md:px-0" role="group" aria-label="Filter by kind and genre">
          {KINDS.map((k) => (
            <Chip key={k.value} selected={k.value === kind} onClick={() => setKind(k.value)}>{k.label}</Chip>
          ))}
          <span aria-hidden="true" className="mx-1 w-px shrink-0 self-stretch bg-white/15" />
          {GENRES.map((g) => (
            <Chip key={g} selected={g === genre} onClick={() => setGenre(g === genre ? null : g)}>{g}</Chip>
          ))}
        </div>

        <div className="mt-6">
          {films.length > 0 ? (
            <FilmGrid films={films} onOpen={onOpen} />
          ) : q ? (
            <SearchNoResults query={query} onSuggest={(s) => { setKind(ALL); setGenre(null); setQuery(s) }} />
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
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([g]) => g)
}
