import { StarShape } from '../../components/film/StarRating'
import { Icon } from '../../components/ui/Icon'
import { Poster } from '../../components/ui/Poster'
import type { Film } from '../../types'

interface PickCardProps {
  film: Film
  selected: boolean
  onToggle: () => void
  /** While marking watched titles: a favorite or a rating would be lost, so it cannot be unpicked here. */
  lock?: 'favorite' | 'rated'
}

/** A poster that can be picked. Selected: white ring and a red check. */
export function PickCard({ film, selected, onToggle, lock }: PickCardProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={`${film.title}, ${film.year}${lock ? `, ${lock}` : ''}`}
      disabled={lock !== undefined}
      onClick={onToggle}
      className="flex flex-col gap-1.5 text-left transition-transform duration-200 active:scale-[0.96]"
    >
      <span className="relative block">
        <Poster
          film={film}
          titleSize="sm"
          className={`aspect-[2/3] w-full ${selected ? 'shadow-[0_0_0_2.5px_#000,0_0_0_4.5px_#fff]!' : ''}`}
        />
        {selected ? (
          <span className="absolute top-2 right-2 flex size-[26px] items-center justify-center rounded-full bg-accent text-white shadow-[0_2px_8px_rgb(0_0_0/0.4)]">
            {lock === 'rated' ? (
              <StarShape className="size-[15px]" />
            ) : (
              <Icon name={lock ? 'heart' : 'check'} filled={lock !== undefined} size={14} strokeWidth={lock ? 2 : 3.2} />
            )}
          </span>
        ) : (
          <span className="absolute top-2 right-2 size-6 rounded-full border-[1.5px] border-white/70 bg-black/25" />
        )}
      </span>
      <span className="text-xs text-white/55">{film.year}</span>
    </button>
  )
}
