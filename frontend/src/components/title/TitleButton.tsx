import { useLibrary } from '../../data/LibraryProvider'
import { TOGGLES } from '../../data/titleActions'
import type { Film } from '../../types'
import { Icon } from '../ui/Icon'
import { useQuickPanel } from './QuickPanel'

/** The one button of a card: it shows where the title is in the library and opens the quick panel. */
export function TitleButton({ film, className = '' }: { film: Film; className?: string }) {
  const mark = useLibrary().markOf(film.id)
  const { open } = useQuickPanel()
  const look = mark && TOGGLES[mark]
  return (
    <button
      type="button"
      aria-haspopup="dialog"
      aria-label={`${film.title}: ${look ? look.state : 'not in your library'}. Change`}
      onClick={(event) => open(film, event.currentTarget)}
      className={`group/state flex size-11 shrink-0 items-center justify-center rounded-full ${className}`}
    >
      <span
        className={`flex size-9 items-center justify-center rounded-full transition-[background-color,scale] group-active/state:scale-90 ${
          look ? 'shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.28)] group-hover/state:bg-white/12' : 'bg-white/12 group-hover/state:bg-white/22'
        } ${mark === 'favorite' ? 'text-accent' : ''}`}
      >
        <Icon name={look?.icon ?? 'plus'} size={18} strokeWidth={2.2} filled={mark === 'favorite' || mark === 'watchlist'} />
      </span>
    </button>
  )
}
