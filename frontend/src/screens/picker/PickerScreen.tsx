import { useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { SearchNoResults } from '../../components/film/SearchNoResults'
import { BackButton } from '../../components/layout/BackButton'
import { GlassButton } from '../../components/ui/GlassButton'
import { SearchField } from '../../components/ui/SearchField'
import { Skeleton } from '../../components/ui/Skeleton'
import { useCatalog } from '../../data/CatalogProvider'
import { idsIn, isWatched, type Patch } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import { usePageTitle } from '../../hooks/usePageTitle'
import type { Film } from '../../types'
import { PickCard } from './PickCard'

const MIN_FAVORITES = 3

const GRID = 'mt-5 grid grid-cols-3 gap-x-2.5 gap-y-4 sm:grid-cols-4 md:grid-cols-6 md:gap-x-5 md:gap-y-6 lg:grid-cols-7'
const PAGE = 'mx-auto min-h-dvh max-w-[1180px] px-5 pt-4 pb-40 md:px-14 md:pt-10'

/** Same grid as the loaded screen, shown while the catalog loads. */
export function PickerSkeleton() {
  return (
    <main aria-busy="true" className={PAGE}>
      <span role="status" className="sr-only">Loading titles</span>
      <Skeleton className="size-11 rounded-full" />
      <Skeleton className="mt-4 h-9 w-[260px] rounded-[10px]" />
      <Skeleton className="mt-2 h-4 w-[300px] max-w-full rounded-md" />
      <Skeleton className="mt-5 h-11 rounded-full" />
      <div className={GRID}>
        {Array.from({ length: 15 }, (_, i) => (
          <Skeleton key={i} className="aspect-[2/3] w-full rounded-(--radius-poster)" />
        ))}
      </div>
    </main>
  )
}

/** Choose favorites. Films only: series have no ratings for the recommendations to learn from. */
export function FavoritesPicker() {
  usePageTitle('Choose favorites')
  const { films } = useCatalog()
  const { library } = useLibrary()
  const count = idsIn(library, 'favorites').length
  const isReady = count >= MIN_FAVORITES
  return (
    <Picker
      titles={films}
      heading="Which films do you love?"
      intro="Choose at least 3. They go to your Favorites and count as watched."
      searchLabel="Search films"
      mode="favorite"
      status={isReady ? `${count} favorites` : `${count} of ${MIN_FAVORITES} chosen`}
      isReady={isReady}
    />
  )
}

/** Mark many watched titles in a row. */
export function WatchedPicker() {
  usePageTitle('What have you seen?')
  const { titles } = useCatalog()
  const { library } = useLibrary()
  return (
    <Picker
      titles={titles}
      heading="What have you seen?"
      intro="Watched titles are never recommended. Your favorites and rated titles are already in."
      searchLabel="Search films and series"
      mode="watched"
      status={`${idsIn(library, 'watched').length} watched`}
      isReady
    />
  )
}

interface PickerProps {
  titles: Film[]
  heading: string
  intro: string
  searchLabel: string
  mode: 'favorite' | 'watched'
  status: string
  isReady: boolean
}

function Picker({ titles, heading, intro, searchLabel, mode, status, isReady }: PickerProps) {
  const { library, markOf, starsOf, change, restore } = useLibrary()
  const [query, setQuery] = useState('')
  const navigate = useNavigate()
  const { state } = useLocation()
  /** What each title chosen on this visit was before. */
  const before = useRef<Patch>({})

  const q = query.trim().toLowerCase()
  const results = q ? titles.filter((f) => f.title.toLowerCase().includes(q)) : titles
  const isChosen = (film: Film) => (mode === 'favorite' ? markOf(film.id) === 'favorite' : isWatched(markOf(film.id)))

  const toggle = (film: Film) => {
    if (!isChosen(film)) {
      before.current[film.id] = library[film.id]
      return change(film, mode === 'favorite' ? 'addFavorite' : 'markWatched', { quiet: true })
    }
    if (film.id in before.current) {
      // Chosen a moment ago, probably by mistake: as if it never happened.
      restore({ [film.id]: before.current[film.id] })
      delete before.current[film.id]
      return
    }
    change(film, mode === 'favorite' ? 'removeFavorite' : 'unmarkWatched', { quiet: true })
  }
  const done = () => (state?.fromApp ? navigate(-1) : navigate('/'))

  return (
    <main className={PAGE}>
      <BackButton fallback="/" />
      <div className="mt-4 flex flex-col gap-1.5">
        <h1 className="m-0 text-[30px] leading-tight font-bold tracking-[-0.025em] md:text-5xl">{heading}</h1>
        <p className="m-0 text-[15px] text-white/65 md:text-[17px]">{intro}</p>
      </div>
      <div className="mt-5 md:max-w-[480px]">
        <SearchField label={searchLabel} placeholder={searchLabel} value={query} onChange={setQuery} />
      </div>

      {results.length > 0 ? (
        <div className={GRID}>
          {results.map((film) => (
            <PickCard
              key={film.id}
              film={film}
              kind={mode}
              selected={isChosen(film)}
              lock={mode === 'favorite' ? undefined : markOf(film.id) === 'favorite' ? 'favorite' : starsOf(film.id) && 'rated'}
              onToggle={() => toggle(film)}
            />
          ))}
        </div>
      ) : (
        <SearchNoResults query={query} onSuggest={setQuery} />
      )}

      <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 bottom-0 h-[170px] bg-[linear-gradient(to_bottom,transparent,rgb(0_0_0/0.85)_60%)]" />
      <div className="glass fixed inset-x-5 bottom-[max(22px,env(safe-area-inset-bottom))] mx-auto flex h-[68px] max-w-[560px] items-center justify-between gap-3 rounded-full py-1.5 pr-1.5 pl-[22px]">
        <span aria-live="polite" className="text-[15px] font-semibold">{status}</span>
        <GlassButton variant="primary" size="lg" disabled={!isReady} onClick={done}>{state?.fromApp ? 'Done' : 'Continue'}</GlassButton>
      </div>
    </main>
  )
}
