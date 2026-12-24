import { useLibrary } from '../../data/LibraryProvider'
import { isWatched } from '../../data/library'
import { togglesOf, TOGGLES } from '../../data/titleActions'
import type { Film } from '../../types'
import { StarRating } from '../film/StarRating'
import { Icon } from '../ui/Icon'

/**
 * Shortcuts over a poster while a mouse is on it. An unseen title: Watchlist, Watched, Favorite.
 * A watched one: its stars and the heart. Only shortcuts: the title button under the poster opens
 * the same actions for touch, the keyboard and screen readers, so nothing depends on hovering.
 */
export function HoverActions({ film }: { film: Film }) {
  const { markOf, starsOf, rate, change } = useLibrary()
  const mark = markOf(film.id)
  const isSeen = isWatched(mark)
  const toggles = togglesOf(mark).filter(({ name, isAvailable }) =>
    mark === 'notInterested' ? name === 'notInterested' : name !== 'notInterested' && isAvailable && !(isSeen && name === 'watched'),
  )
  return (
    <div
      // The focus stays where the keyboard left it: this row goes away with the mouse.
      onMouseDown={(event) => event.preventDefault()}
      className={`pointer-events-auto flex w-full animate-[fade-in_0.15s] items-center rounded-b-(--radius-poster) bg-[linear-gradient(to_top,rgb(0_0_0/0.92),rgb(0_0_0/0.75)_60%,transparent)] px-1.5 pt-9 pb-1.5 ${isSeen ? 'justify-between' : 'justify-center gap-1.5'}`}
    >
      {isSeen && <StarRating size="sm" title={film.title} value={starsOf(film.id)} onRate={(stars) => rate(film, stars)} />}
      {toggles.map(({ name, isOn, action, label }) => (
        <button
          key={name}
          type="button"
          tabIndex={-1}
          title={label}
          aria-label={`${label}, ${film.title}`}
          onClick={(event) => event.detail < 2 && change(film, action, { offerRating: true })}
          className={`flex h-9 shrink-0 items-center justify-center rounded-full hover:bg-white/25 active:scale-90 ${isSeen ? 'w-7' : 'w-9 bg-white/16'} ${isOn && name === 'favorite' ? 'text-accent' : ''}`}
        >
          <Icon name={TOGGLES[name].icon} size={18} strokeWidth={2.2} filled={isOn && name !== 'notInterested'} />
        </button>
      ))}
    </div>
  )
}
