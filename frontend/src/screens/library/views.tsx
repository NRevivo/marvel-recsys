import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { HeroArt } from '../../components/film/HeroArt'
import { StarRating } from '../../components/film/StarRating'
import { LeadButton } from '../../components/title/ActionButton'
import { TitleLine } from '../../components/title/Rating'
import { TitleButton } from '../../components/title/TitleButton'
import { TitleCard } from '../../components/title/TitleCard'
import { Chip } from '../../components/ui/Chip'
import { Poster } from '../../components/ui/Poster'
import { useCatalog } from '../../data/CatalogProvider'
import { SORTS, watchedIds, type Library, type Sort } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import type { Film } from '../../types'
import { useShell } from '../Shell'

interface ViewProps {
  /** At least one, latest first. */
  films: Film[]
}

const facts = (film: Film) => [film.year, film.runtime].filter(Boolean).join(' · ')

/** The latest addition as a wide picture, the rest as a list you can act on without opening it. */
export function WatchlistView({ films: [latest, ...rest] }: ViewProps) {
  return (
    <div className="flex flex-col gap-8 md:gap-10">
      <article className="relative isolate flex min-h-[400px] flex-col justify-end overflow-hidden rounded-[28px] shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.2)] md:min-h-[460px] md:rounded-[36px]">
        <div className="absolute inset-0 -z-10">
          <HeroArt film={latest} />
          <div className="absolute inset-0 bg-[linear-gradient(to_top,rgb(0_0_0/0.94),rgb(0_0_0/0.72)_52%,transparent_85%)] md:bg-[linear-gradient(75deg,rgb(0_0_0/0.9),rgb(0_0_0/0.35)_50%,transparent_75%)]" />
        </div>
        <div className="flex flex-col items-start gap-2 p-5 md:max-w-[620px] md:p-10">
          <p className="m-0 text-[15px] font-medium text-white/80">Added last</p>
          <h2 className="m-0 text-[34px] leading-[1.02] font-bold tracking-[-0.03em] text-balance md:text-[54px]">
            <Link to={`/title/${latest.id}`} className="underline-offset-6 hover:underline hover:decoration-2">{latest.title}</Link>
          </h2>
          <p className="m-0 text-[15px] text-white/70">{facts(latest)} · {latest.genres.join(', ')}</p>
          <div className="mt-3 flex items-center gap-2">
            <LeadButton film={latest} variant="primary" size="md" />
            <TitleButton film={latest} />
          </div>
        </div>
      </article>

      {rest.length > 0 && (
        <ul className="m-0 grid list-none gap-x-12 p-0 md:grid-cols-2">
          {rest.map((film) => (
            <Row key={film.id} film={film} />
          ))}
        </ul>
      )}
    </div>
  )
}

const SORT_LABEL: Record<Sort, string> = { recent: 'Recently added', 'rating-high': 'Highest rated', 'rating-low': 'Lowest rated' }

/** How far through Marvel, then the history with its stars. The heart makes a watched title a favorite. */
export function WatchedView({ films }: ViewProps) {
  const { byId, titles, films: allFilms } = useCatalog()
  const { library } = useLibrary()
  const [params, setParams] = useSearchParams()
  const sort = SORTS.find((name) => name === params.get('sort')) ?? 'recent'
  const onlyUnrated = params.get('show') === 'unrated'

  // The order and the filter go by the ratings from when they were chosen. Otherwise a title would
  // jump away from under the finger that rates it.
  const [ratings, setRatings] = useState<Library>(library)
  const choose = (name: 'sort' | 'show', value: string | null) => {
    setRatings(library)
    setParams((current) => {
      const next = new URLSearchParams(current)
      if (value) next.set(name, value)
      else next.delete(name)
      return next
    }, { replace: true, preventScrollReset: true })
  }

  const seenFilms = films.filter((f) => f.kind === 'film').length
  const unrated = films.filter((f) => !library[f.id].rating).length
  const shown = watchedIds(library, sort, ratings)
    .filter((id) => !onlyUnrated || !(ratings[id] ?? library[id]).rating)
    .flatMap((id) => byId.get(id) ?? [])

  return (
    <div className="flex flex-col gap-8 md:gap-11">
      <dl className="m-0 flex flex-wrap gap-x-6 md:gap-x-14">
        <Progress label="Films" seen={seenFilms} total={allFilms.length} />
        <Progress label="Series" seen={films.length - seenFilms} total={titles.length - allFilms.length} />
      </dl>
      <div>
        <div role="group" aria-label="Sort and filter" className="no-scrollbar -mx-5 mb-5 flex gap-2 overflow-x-auto px-5 md:mx-0 md:mb-7 md:flex-wrap md:px-0">
          {SORTS.map((name) => (
            <Chip key={name} selected={name === sort} onClick={() => choose('sort', name === 'recent' ? null : name)}>{SORT_LABEL[name]}</Chip>
          ))}
          <span aria-hidden="true" className="mx-1 w-px shrink-0 self-stretch bg-white/15" />
          <Chip selected={onlyUnrated} onClick={() => choose('show', onlyUnrated ? null : 'unrated')}>Not rated yet ({unrated})</Chip>
        </div>
        {shown.length > 0 ? (
          <ul className="m-0 grid list-none grid-cols-3 gap-x-2.5 gap-y-5 p-0 sm:grid-cols-4 md:grid-cols-5 md:gap-x-5 md:gap-y-7 lg:grid-cols-6">
            {shown.map((film) => <WatchedPoster key={film.id} film={film} />)}
          </ul>
        ) : (
          <p className="mt-12 text-center text-[17px] text-white/70">You have rated everything you've watched.</p>
        )}
      </div>
    </div>
  )
}

function Progress({ label, seen, total }: { label: string; seen: number; total: number }) {
  return (
    <div className="flex min-w-[140px] flex-1 flex-col gap-2 md:max-w-[340px]">
      <dt className="order-2 text-[15px] text-white/70">{label} watched, of {total}</dt>
      <dd className="order-1 m-0 text-[44px] leading-none font-bold tracking-[-0.03em] tabular-nums md:text-[64px]">{seen}</dd>
      <div aria-hidden="true" className="order-3 h-[3px] rounded-full bg-white/18">
        <div className="h-full rounded-full bg-white transition-[width] duration-500" style={{ width: `${(100 * seen) / total}%` }} />
      </div>
    </div>
  )
}

/** With a mouse on a wide screen the stars are open for rating many in a row. Else the panel has them. */
function WatchedPoster({ film }: { film: Film }) {
  const { starsOf, rate } = useLibrary()
  return (
    <li className="min-w-0">
      <TitleCard
        film={film}
        line={
          <>
            <span className="hidden xl:pointer-fine:block">
              <StarRating size="sm" title={film.title} value={starsOf(film.id)} onRate={(next) => rate(film, next)} />
            </span>
            <span className="min-w-0 xl:pointer-fine:hidden"><TitleLine film={film} /></span>
          </>
        }
      />
    </li>
  )
}

/** Few and large: these are the titles that everything else on the site starts from. */
export function FavoritesView({ films }: ViewProps) {
  const { neededFavorites } = useShell()
  const left = neededFavorites - films.length
  return (
    <div className="flex flex-col gap-7">
      {left > 0 && (
        <p className="m-0 text-[17px] font-semibold">Add {left} more to get personal recommendations.</p>
      )}
      <ul className="m-0 grid list-none grid-cols-2 gap-x-4 gap-y-7 p-0 sm:grid-cols-3 md:gap-x-8 md:gap-y-10 lg:grid-cols-4">
        {films.map((film) => (
          <li key={film.id} className="min-w-0"><TitleCard film={film} posterClass="rounded-[20px]! shadow-[0_24px_60px_rgb(0_0_0/0.6)]" /></li>
        ))}
      </ul>
    </div>
  )
}

export function NotInterestedView({ films }: ViewProps) {
  return (
    <ul className="m-0 grid list-none gap-x-12 p-0 md:grid-cols-2">
      {films.map((film) => <Row key={film.id} film={film} isDimmed />)}
    </ul>
  )
}

/** One title in a list: its next step, and the title button. On a phone the step is under the name. */
function Row({ film, isDimmed = false }: { film: Film; isDimmed?: boolean }) {
  return (
    <li className="flex items-center gap-4 border-t border-white/12 py-3">
      <Link to={`/title/${film.id}`} aria-hidden="true" tabIndex={-1} className="shrink-0">
        <Poster film={film} showTitle={false} className={`h-[96px] w-16 rounded-[9px]! ${isDimmed ? 'opacity-50' : ''}`} />
      </Link>
      <div className="flex min-w-0 flex-1 flex-col items-start gap-1.5 sm:flex-row sm:items-center sm:gap-3">
        <Link to={`/title/${film.id}`} className="group flex min-w-0 flex-col gap-0.5 sm:flex-1">
          <span className="line-clamp-2 text-[17px] leading-tight font-semibold tracking-[-0.01em] group-hover:underline">{film.title}</span>
          <span className="text-[13px] text-white/60">{facts(film)}</span>
        </Link>
        <LeadButton film={film} />
      </div>
      <TitleButton film={film} className="-mr-1" />
    </li>
  )
}
