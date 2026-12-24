import { isWatched } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import { LOVED_FROM, TOGGLES } from '../../data/titleActions'
import type { Film } from '../../types'
import { StarShape } from '../film/StarRating'
import { Icon } from '../ui/Icon'

/** The heart. Next to the stars and apart from them: neither changes the other. */
export function FavoriteButton({ film, className = '' }: { film: Film; className?: string }) {
  const { markOf, change } = useLibrary()
  const isOn = markOf(film.id) === 'favorite'
  const { state, icon, add, remove } = TOGGLES.favorite
  return (
    <button
      type="button"
      aria-pressed={isOn}
      title={(isOn ? remove : add).label}
      onClick={() => change(film, (isOn ? remove : add).action)}
      className={`flex h-11 min-w-11 shrink-0 items-center justify-center gap-1.5 rounded-full px-2.5 text-[15px] font-semibold transition-[background-color,scale] hover:bg-white/10 active:scale-95 ${className}`}
    >
      <Icon name={icon} size={21} filled={isOn} className={isOn ? 'text-accent' : ''} />
      <span className="max-sm:sr-only">{state}</span>
    </button>
  )
}

/** One line about what the stars and the heart do, for where the title is now. */
export function RatingNote({ film }: { film: Film }) {
  const { markOf, starsOf, change } = useLibrary()
  const mark = markOf(film.id)
  const stars = starsOf(film.id)
  const text = 'm-0 min-h-5 text-[13px] leading-5 text-white/70'
  if (mark === 'favorite') return <p className={text}>Your favorites shape your picks.</p>
  if (mark === 'notInterested') return <p className={text}>Not interested: kept off your picks.</p>
  if (!isWatched(mark)) return <p className={text}>Rating it also marks it as watched.</p>
  if (!stars || stars < LOVED_FROM) return <p className={text}>Favorites shape your picks, ratings don't.</p>
  return (
    <p className={text}>
      Loved it?{' '}
      <button type="button" onClick={() => change(film, 'addFavorite')} className="relative font-semibold text-white underline underline-offset-3 after:absolute after:-inset-x-2 after:-inset-y-3">
        {TOGGLES.favorite.add.label}
      </button>{' '}
      to shape your picks.
    </p>
  )
}

/** Under a title: your stars when you watched it, else what it is. */
export function TitleLine({ film }: { film: Film }) {
  const { markOf, starsOf } = useLibrary()
  const stars = starsOf(film.id)
  if (stars) {
    return (
      <span className="flex min-w-0 items-center gap-1 tabular-nums">
        <StarShape className="size-3.5 shrink-0 text-star" />
        <span className="font-semibold text-white"><span className="sr-only">Your rating: </span>{stars.toFixed(1)}</span>
        <span className="truncate">· {film.year}</span>
      </span>
    )
  }
  return <span className="truncate">{isWatched(markOf(film.id)) ? `Not rated · ${film.year}` : `${film.year} · ${film.kind === 'series' ? 'Series' : 'Film'}`}</span>
}
