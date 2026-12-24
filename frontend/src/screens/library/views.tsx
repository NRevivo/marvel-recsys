import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { HeroArt } from '../../components/film/HeroArt'
import { GlassButton } from '../../components/ui/GlassButton'
import { Icon } from '../../components/ui/Icon'
import { Poster } from '../../components/ui/Poster'
import { useCatalog } from '../../data/CatalogProvider'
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
            <GlassButton variant="primary" icon="eye" onClick={() => change(latest, 'markWatched')}>Mark as watched</GlassButton>
            <GlassButton icon="close" aria-label={`Remove ${latest.title} from Watchlist`} onClick={() => change(latest, 'removeFromWatchlist')} />
          </div>
        </div>
      </article>

      {rest.length > 0 && (
        <ul className="m-0 grid list-none gap-x-12 p-0 md:grid-cols-2">
          {rest.map((film) => (
            <Row key={film.id} film={film}>
              <GlassButton variant="quiet" size="sm" className="h-11!" aria-label={`Mark ${film.title} as watched`} onClick={() => change(film, 'markWatched')}>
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

/** How far through Marvel, then the history. The heart is where a watched title becomes a favorite. */
export function WatchedView({ films }: ViewProps) {
  const { titles, films: allFilms } = useCatalog()
  const seenFilms = films.filter((f) => f.kind === 'film').length
  return (
    <div className="flex flex-col gap-9 md:gap-12">
      <dl className="m-0 flex flex-wrap gap-x-6 md:gap-x-14">
        <Progress label="Films" seen={seenFilms} total={allFilms.length} />
        <Progress label="Series" seen={films.length - seenFilms} total={titles.length - allFilms.length} />
      </dl>
      <ul className="m-0 grid list-none grid-cols-3 gap-x-2.5 gap-y-4 p-0 sm:grid-cols-4 md:grid-cols-5 md:gap-x-5 md:gap-y-6 lg:grid-cols-6">
        {films.map((film) => <WatchedPoster key={film.id} film={film} />)}
      </ul>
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
  const { markOf, change } = useLibrary()
  const isFavorite = markOf(film.id) === 'favorite'
  return (
    <li className="relative">
      <Link to={`/title/${film.id}`} aria-label={`${film.title}, ${film.year}`} className="group flex flex-col gap-1.5">
        <Poster film={film} className="aspect-[2/3] w-full transition-transform duration-250 ease-apple group-hover:scale-[1.03]" />
        <span className="truncate text-xs text-white/60 md:text-sm">{film.year} · {film.kind === 'series' ? 'Series' : 'Film'}</span>
      </Link>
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

/** Few and large: these are the titles that everything else on the site starts from. */
export function FavoritesView({ films }: ViewProps) {
  const { neededFavorites } = useShell()
  const { change } = useLibrary()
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
                <span className="mt-0.5 text-[13px] text-white/60 md:text-[15px]">{film.year}</span>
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
