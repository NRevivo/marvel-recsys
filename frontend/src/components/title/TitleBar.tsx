import { useLibrary } from '../../data/LibraryProvider'
import { leadOf, TOGGLES, togglesOf } from '../../data/titleActions'
import type { Film } from '../../types'
import { StarRating } from '../film/StarRating'
import { GlassButton } from '../ui/GlassButton'
import { ActionButton } from './ActionButton'
import { FavoriteButton, RatingNote } from './Rating'

interface TitleBarProps {
  film: Film
  /** After an answer to a recommendation: moving on becomes the main step. */
  onNext?: () => void
}

/**
 * Everything a visitor can do with one title, for the main recommendation and the title's own page:
 * the next step, the other moves, the stars and the heart. It stays in place through every answer.
 */
export function TitleBar({ film, onNext }: TitleBarProps) {
  const { markOf, starsOf, rate, change } = useLibrary()
  const mark = markOf(film.id)
  const stars = starsOf(film.id)
  const lead = onNext ? undefined : leadOf(mark)
  const others = togglesOf(mark).filter(
    ({ name, isOn, isAvailable }) =>
      isAvailable && name !== 'favorite' && name !== lead?.name && (!onNext || isOn || name === 'watched'),
  )
  // On a phone: the main step on a row of its own, the others share the next one. Always two rows
  // around an answer, so the title above does not move.
  const mainClass = 'max-md:col-span-2'

  return (
    <div role="group" aria-label={`${film.title} in your library`} className="flex w-full max-w-[600px] flex-col gap-2">
      <div className="grid grid-cols-[1.1fr_1fr] gap-2 md:flex md:flex-wrap">
        {/* One button that changes its step, so the keyboard focus stays on it after an answer. */}
        {(onNext || lead) && (
          <GlassButton
            variant="primary"
            size="bar"
            icon={!lead || lead.name === 'notInterested' ? undefined : TOGGLES[lead.name].icon}
            trailingIcon={onNext && 'chevron'}
            className={mainClass}
            onClick={(event) => {
              if (event.detail > 1) return // the second click of a double click
              if (onNext) onNext()
              else change(film, lead!.action)
            }}
          >
            {onNext ? 'Next pick' : lead!.label}
          </GlassButton>
        )}
        {others.map((toggle) => (
          <ActionButton key={toggle.name} film={film} toggle={toggle} size="bar" className={others.length === 1 ? mainClass : ''} />
        ))}
      </div>
      <div className="flex h-11 items-center gap-2.5 md:gap-4">
        {!stars && <span className="shrink-0 text-[15px] text-white/75">{mark === 'watched' || mark === 'favorite' ? 'How was it?' : 'Seen it?'}</span>}
        <StarRating size="md" title={film.title} value={stars} onRate={(next) => rate(film, next)} />
        {stars && (
          <button type="button" onClick={() => rate(film, null)} className="h-11 rounded-full px-2 text-[13px] text-white/70 hover:text-white">
            Clear<span className="sr-only"> rating</span>
          </button>
        )}
        <FavoriteButton film={film} className="ml-auto max-md:-mr-2.5" />
      </div>
      <RatingNote film={film} />
    </div>
  )
}
