import { useLibrary } from '../../data/LibraryProvider'
import { leadOf, TOGGLES, type Toggle } from '../../data/titleActions'
import type { Film } from '../../types'
import { GlassButton } from '../ui/GlassButton'

interface ActionButtonProps {
  film: Film
  toggle: Toggle
  variant?: 'primary' | 'quiet'
  size?: 'sm' | 'md' | 'bar'
  /** For a place without stars: the message after "Mark as watched" offers to rate. */
  offerRating?: boolean
  /** Say the title too, where several titles have the same button. */
  namesTitle?: boolean
  className?: string
}

/** One library action as a button. A state that is on has an outline and its name; the rest are verbs. */
export function ActionButton({ film, toggle, variant = 'quiet', size = 'md', offerRating, namesTitle, className = '' }: ActionButtonProps) {
  const { change } = useLibrary()
  const { state, icon } = TOGGLES[toggle.name]
  const showsState = toggle.isOn && variant === 'quiet'
  const text = showsState ? state : toggle.label
  const label = [text, showsState && toggle.label, namesTitle && film.title].filter(Boolean).join(', ')
  return (
    <GlassButton
      variant={showsState ? 'state' : variant}
      size={size}
      icon={toggle.name === 'notInterested' && toggle.action === 'clearNotInterested' && !showsState ? undefined : icon}
      iconFilled={showsState && icon === 'bookmark'}
      aria-label={label === text ? undefined : label}
      title={showsState ? toggle.label : undefined}
      className={className}
      // The second click of a double click would land on the button that took this one's place.
      onClick={(event) => event.detail < 2 && change(film, toggle.action, { offerRating })}
    >
      {text}
    </GlassButton>
  )
}

/** The next step for a title in a list, e.g. "Mark as watched" on the Watchlist. */
export function LeadButton({ film, variant = 'quiet', size = 'sm' }: { film: Film; variant?: 'primary' | 'quiet'; size?: 'sm' | 'md' | 'bar' }) {
  const lead = leadOf(useLibrary().markOf(film.id))
  if (!lead) return null
  // "Bring back" is a step here, not the state "Not interested".
  return <ActionButton film={film} toggle={{ ...lead, isOn: false }} variant={variant} size={size} offerRating namesTitle />
}
