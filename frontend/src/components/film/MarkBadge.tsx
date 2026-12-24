import type { Mark } from '../../data/library'
import { Icon, type IconName } from '../ui/Icon'

export const MARK_LABEL: Record<Mark, string> = {
  watchlist: 'in Watchlist',
  watched: 'watched',
  favorite: 'favorite',
  notInterested: 'not interested',
}
const ICON: Record<Mark, IconName> = { watchlist: 'bookmark', watched: 'eye', favorite: 'heart', notInterested: 'hide' }

/** Small sign on a poster: where the title is in the library. The link around it says it in words. */
export function MarkBadge({ mark }: { mark: Mark }) {
  return (
    <span aria-hidden="true" className="absolute top-2 right-2 flex size-7 items-center justify-center rounded-full bg-black/70 text-white shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.3)]">
      <Icon name={ICON[mark]} size={14} strokeWidth={2.4} filled={mark === 'favorite' || mark === 'watchlist'} />
    </span>
  )
}
