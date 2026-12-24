import { useLibrary } from '../../data/LibraryProvider'
import { isWatched, type Action } from '../../data/library'
import type { Film } from '../../types'
import { StarRating } from './StarRating'
import { GlassButton } from '../ui/GlassButton'
import { Icon, type IconName } from '../ui/Icon'

interface TitleActionsProps {
  film: Film
  /** centered: under a centered hero on mobile. */
  align?: 'centered' | 'left'
  size?: 'sm' | 'md'
}

/**
 * The answers to a recommendation. The main one saves the title for later; "Watched" and "Not
 * interested" are quieter. Every answer takes the title off the page.
 */
export function RecommendationActions({ film, align = 'left', size = 'md' }: TitleActionsProps) {
  const { change } = useLibrary()
  const quiet = 'flex h-11 items-center gap-1.5 rounded-full px-2.5 text-[15px] font-medium text-white/75 transition-colors hover:bg-white/10 hover:text-white'
  return (
    <div className={`flex flex-wrap items-center gap-x-1 gap-y-1.5 ${align === 'centered' ? 'justify-center md:justify-start' : 'justify-start'}`}>
      <GlassButton
        variant="primary"
        icon="bookmark"
        size={size}
        className={align === 'centered' ? 'max-md:mx-10 md:mr-2' : 'mr-1'}
        onClick={() => change(film, 'addToWatchlist')}
      >
        Add to Watchlist
      </GlassButton>
      <button type="button" className={quiet} onClick={() => change(film, 'markWatched', { askRating: true })}>
        <Icon name="eye" size={18} /> Mark as watched
      </button>
      <button type="button" className={quiet} onClick={() => change(film, 'markNotInterested')}>
        <Icon name="hide" size={17} /> Not interested
      </button>
    </div>
  )
}

/** On a title's own page: where it is in the library, and every move that is possible from there. */
export function LibraryControls({ film }: { film: Film }) {
  const { markOf, change } = useLibrary()
  const mark = markOf(film.id)
  const watched = isWatched(mark)
  const toggle = (isOn: boolean, on: Action, off: Action) => () => change(film, isOn ? off : on)

  return (
    <div className="flex flex-col items-start gap-1.5">
      <div role="group" aria-label={`${film.title} in your library`} className="glass flex w-full max-w-[440px] gap-1 rounded-[26px] p-1.5">
        {/* A watched title has nothing to wait for, so the Watchlist is not offered. */}
        {!watched && (
          <Toggle
            icon="bookmark"
            label={mark === 'watchlist' ? 'In Watchlist' : 'Watchlist'}
            isOn={mark === 'watchlist'}
            onClick={toggle(mark === 'watchlist', 'addToWatchlist', 'removeFromWatchlist')}
          />
        )}
        <Toggle icon="eye" label="Watched" isOn={watched} onClick={toggle(watched, 'markWatched', 'unmarkWatched')} />
        <Toggle icon="heart" label="Favorite" isOn={mark === 'favorite'} onClick={toggle(mark === 'favorite', 'addFavorite', 'removeFavorite')} />
      </div>
      {!watched && (
        <button
          type="button"
          onClick={toggle(mark === 'notInterested', 'markNotInterested', 'clearNotInterested')}
          className="flex h-11 items-center gap-1.5 rounded-full px-3 text-[15px] font-medium text-white/70 hover:bg-white/10 hover:text-white"
        >
          <Icon name="hide" size={17} />
          {mark === 'notInterested' ? 'Marked not interested. Bring back' : 'Not interested'}
        </button>
      )}
    </div>
  )
}

/** The visitor's own stars. Apart from the favorite heart: neither changes the other. */
export function RatingControl({ film }: { film: Film }) {
  const { markOf, starsOf, rate } = useLibrary()
  const stars = starsOf(film.id)
  return (
    <section className="w-full max-w-[320px]">
      <div className="flex h-11 items-center justify-between">
        <h2 className="m-0 text-[17px] font-semibold tracking-[-0.01em]">Your rating</h2>
        {stars && (
          <button type="button" onClick={() => rate(film, null)} className="-mr-3 h-11 rounded-full px-3 text-[15px] font-medium text-white/70 hover:bg-white/10 hover:text-white">
            Clear rating
          </button>
        )}
      </div>
      <StarRating title={film.title} value={stars} onRate={(next) => rate(film, next)} />
      <p className="m-0 mt-1.5 text-[13px] leading-snug text-white/70">
        {isWatched(markOf(film.id)) ? '' : 'Rating it also marks it as watched. '}Ratings don't change your recommendations yet.
      </p>
    </section>
  )
}

function Toggle({ icon, label, isOn, onClick }: { icon: IconName; label: string; isOn: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={isOn}
      onClick={onClick}
      className={`flex h-16 flex-1 flex-col items-center justify-center gap-1 rounded-[20px] text-[13px] font-semibold transition-colors duration-200 ${
        isOn ? 'bg-white text-black' : 'text-white hover:bg-white/12'
      }`}
    >
      <Icon name={icon} size={21} filled={isOn && icon !== 'eye'} strokeWidth={isOn ? 2.4 : 1.9} />
      {label}
    </button>
  )
}
