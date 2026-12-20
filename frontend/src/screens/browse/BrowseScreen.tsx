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
/** Genres in the order they appear most, so the common ones come first. */
const GENRES = [ALL, ...countGenres(catalog)]

interface BrowseScreenProps {
  /** Changes every time the search button is pressed, to focus the field. */
  focusSearchKey: number
  onOpen: (film: Film) => void
  onProfile: () => void
}

/** The whole catalog: search by title, filter by genre. */
export function BrowseScreen({ focusSearchKey, onOpen, onProfile }: BrowseScreenProps) {
  const [query, setQuery] = useState('')
  const [genre, setGenre] = useState(ALL)
  const searchRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (focusSearchKey > 0) searchRef.current?.querySelector('input')?.focus()
  }, [focusSearchKey])

  const q = query.trim().toLowerCase()
  const films = catalog.filter(
    (f) => (genre === ALL || f.genres.includes(genre)) && (!q || f.title.toLowerCase().includes(q)),
  )

  return (
    <>
      <MobileHeader title="Browse" variant="page" onProfile={onProfile} />
      <main className="mx-auto max-w-[1440px] px-5 pt-[76px] pb-32 md:px-14 md:pt-32 md:pb-20">
        <PageTitle title="Browse" subtitle={`${catalog.length} Marvel films`} />

        <div ref={searchRef} className="mt-5 md:max-w-[480px]">
          <SearchField label="Search films" placeholder="Search films" value={query} onChange={setQuery} />
        </div>

        <div className="no-scrollbar -mx-5 mt-4 flex gap-2 overflow-x-auto px-5 md:mx-0 md:flex-wrap md:px-0" role="group" aria-label="Filter by genre">
          {GENRES.map((g) => (
            <Chip key={g} selected={g === genre} onClick={() => setGenre(g)}>{g}</Chip>
          ))}
        </div>

        <div className="mt-6">
          {films.length > 0 ? (
            <FilmGrid films={films} onOpen={onOpen} />
          ) : q ? (
            <SearchNoResults query={query} onSuggest={(s) => { setGenre(ALL); setQuery(s) }} />
          ) : (
            <p className="mt-16 text-center text-[15px] text-white/60">No {genre.toLowerCase()} films yet.</p>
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
