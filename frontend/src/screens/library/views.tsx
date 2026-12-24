import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { HeroArt } from '../../components/film/HeroArt'
import { StarRating, StarShape } from '../../components/film/StarRating'
import { Chip } from '../../components/ui/Chip'
import { GlassButton } from '../../components/ui/GlassButton'
import { Icon } from '../../components/ui/Icon'
import { Poster } from '../../components/ui/Poster'
import { useCatalog } from '../../data/CatalogProvider'
import { SORTS, watchedIds, type Library, type Sort, type Stars } from '../../data/library'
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
  const { change } = useLibrary()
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
          <div className="mt-3 flex flex-wrap gap-2.5">
            <GlassButton variant="primary" icon="eye" onClick={() => change(latest, 'markWatched', { askRating: true })}>Mark as watched</GlassButton>
            <GlassButton icon="close" aria-label={`Remove ${latest.title} from Watchlist`} onClick={() => change(latest, 'removeFromWatchlist')} />
          </div>
        </div>
      </article>

      {rest.length > 0 && (
        <ul className="m-0 grid list-none gap-x-12 p-0 md:grid-cols-2">
          {rest.map((film) => (
            <Row key={film.id} film={film}>
              <GlassButton variant="quiet" size="sm" className="h-11!" aria-label={`Mark ${film.title} as watched`} onClick={() => change(film, 'markWatched', { askRating: true })}>
                Watched
              </GlassButton>
              <RowRemove label={`Remove ${film.title} from Watchlist`} onClick={() => change(film, 'removeFromWatchlist')} />
            </Row>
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

function WatchedPoster({ film }: { film: Film }) {
  const { markOf, starsOf, change } = useLibrary()
  const isFavorite = markOf(film.id) === 'favorite'
  return (
    <li className="relative">
      <Link to={`/title/${film.id}`} aria-label={`${film.title}, ${film.year}`} className="group block">
        <Poster film={film} className="aspect-[2/3] w-full transition-transform duration-250 ease-apple group-hover:scale-[1.03]" />
      </Link>
      <QuickRating film={film} stars={starsOf(film.id)} />
      <button
        type="button"
        aria-pressed={isFavorite}
        aria-label={`Favorite: ${film.title}`}
        onClick={() => change(film, isFavorite ? 'removeFavorite' : 'addFavorite')}
        className={`absolute top-1 right-1 flex size-11 items-center justify-center rounded-full transition-transform active:scale-90 ${isFavorite ? 'text-accent' : 'text-white'}`}
      >
        <span className="flex size-9 items-center justify-center rounded-full bg-black/70 shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.3)]">
          <Icon name="heart" size={18} filled={isFavorite} strokeWidth={2.1} />
        </span>
      </button>
    </li>
  )
}

/**
 * Rate without leaving the list. With a mouse, on the stars under the poster. On a touch screen half
 * a star there would be 10 px wide, so a button opens the large stars at the bottom of the screen.
 */
function QuickRating({ film, stars }: { film: Film; stars?: Stars }) {
  const { rate, openRating } = useLibrary()
  return (
    <>
      <div className="mt-1 hidden h-9 items-center justify-between lg:pointer-fine:flex">
        <StarRating size="sm" title={film.title} value={stars} onRate={(next) => rate(film, next)} />
        {stars && (
          <button
            type="button"
            aria-label={`Clear your rating of ${film.title}`}
            title="Clear rating"
            onClick={() => rate(film, null)}
            className="flex h-9 w-6 items-center justify-center rounded-full text-white/60 hover:bg-white/12 hover:text-white"
          >
            <Icon name="close" size={13} strokeWidth={2.6} />
          </button>
        )}
      </div>
      <button
        type="button"
        aria-label={stars ? `${film.title}: ${stars} stars. Change` : `Rate ${film.title}`}
        onClick={() => openRating(film)}
        className="flex h-11 w-full items-center gap-1.5 rounded-lg px-0.5 text-[15px] font-semibold active:bg-white/10 lg:pointer-fine:hidden"
      >
        <StarShape className={`size-[18px] ${stars ? 'text-star' : 'text-white/45'}`} />
        <span className={stars ? 'tabular-nums' : 'font-medium text-white/70'}>{stars ? stars.toFixed(1) : 'Rate'}</span>
      </button>
    </>
  )
}

/** Few and large: these are the titles that everything else on the site starts from. */
export function FavoritesView({ films }: ViewProps) {
  const { neededFavorites } = useShell()
  const { change, starsOf } = useLibrary()
  const left = neededFavorites - films.length
  return (
    <div className="flex flex-col gap-7">
      {left > 0 && (
        <p className="m-0 text-[17px] font-semibold">Add {left} more to get personal recommendations.</p>
      )}
      <ul className="m-0 grid list-none grid-cols-2 gap-x-4 gap-y-7 p-0 sm:grid-cols-3 md:gap-x-8 md:gap-y-10 lg:grid-cols-4">
        {films.map((film) => (
          <li key={film.id} className="flex flex-col gap-3">
            <Link to={`/title/${film.id}`} aria-label={`${film.title}, ${film.year}`} className="group">
              <Poster film={film} titleSize="lg" className="aspect-[2/3] w-full rounded-[20px]! shadow-[0_24px_60px_rgb(0_0_0/0.6)] transition-transform duration-300 ease-apple group-hover:-translate-y-1.5" />
            </Link>
            <div className="flex items-start justify-between gap-1">
              <div className="flex min-w-0 flex-col">
                <h2 className="m-0 text-[17px] leading-tight font-semibold tracking-[-0.01em] md:text-xl">{film.title}</h2>
                <span className="mt-0.5 flex items-center gap-1 text-[13px] text-white/60 md:text-[15px]">
                  {film.year}
                  {starsOf(film.id) && (
                    <>
                      <span aria-hidden="true">·</span>
                      <StarShape className="size-3.5 text-star" />
                      <span className="sr-only">Your rating:</span>
                      <span className="font-semibold text-white tabular-nums">{starsOf(film.id)!.toFixed(1)}</span>
                    </>
                  )}
                </span>
              </div>
              <button
                type="button"
                aria-label={`Remove ${film.title} from Favorites`}
                onClick={() => change(film, 'removeFavorite')}
                className="-mt-2.5 -mr-2 flex size-11 shrink-0 items-center justify-center rounded-full text-accent hover:bg-white/10"
              >
                <Icon name="heart" size={21} filled />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function NotInterestedView({ films }: ViewProps) {
  const { change } = useLibrary()
  return (
    <ul className="m-0 grid list-none gap-x-12 p-0 md:grid-cols-2">
      {films.map((film) => (
        <Row key={film.id} film={film} isDimmed>
          <GlassButton variant="quiet" size="sm" className="h-11!" aria-label={`Bring back ${film.title}`} onClick={() => change(film, 'clearNotInterested')}>
            Bring back
          </GlassButton>
        </Row>
      ))}
    </ul>
  )
}

function Row({ film, isDimmed = false, children }: { film: Film; isDimmed?: boolean; children: ReactNode }) {
  return (
    <li className="flex items-center gap-1 border-t border-white/12 py-3">
      <Link to={`/title/${film.id}`} className="group flex min-w-0 flex-1 items-center gap-4 pr-2">
        <Poster film={film} showTitle={false} className={`h-[84px] w-14 shrink-0 rounded-[9px]! ${isDimmed ? 'opacity-50' : ''}`} />
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="line-clamp-2 text-[17px] leading-tight font-semibold tracking-[-0.01em] group-hover:underline">{film.title}</span>
          <span className="text-[13px] text-white/60">{facts(film)}</span>
        </span>
      </Link>
      {children}
    </li>
  )
}

function RowRemove({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} onClick={onClick} className="-mr-2 flex size-11 shrink-0 items-center justify-center rounded-full text-white/60 hover:bg-white/10 hover:text-white">
      <Icon name="close" size={17} strokeWidth={2.2} />
    </button>
  )
}
