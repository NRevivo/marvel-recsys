import type { Film, Taste } from '../../types'
import { PosterStack } from '../ui/PosterStack'
import { ToneMeter } from '../ui/ToneMeter'

interface TasteCardProps {
  taste: Taste
  picks: Film[]
  onEdit: () => void
}

/** "Your taste": the user's picks, a one-line summary and where they sit on the tone scale. */
export function TasteCard({ taste, picks, onEdit }: TasteCardProps) {
  return (
    <section aria-label="Your taste" className="flex h-full flex-col justify-between gap-4 rounded-(--radius-card) bg-surface p-[18px] md:gap-7 md:rounded-[28px] md:p-7">
      <div className="flex items-center gap-3.5 md:gap-[18px]">
        <PosterStack films={picks.slice(0, 3)} />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="text-[13px] text-white/55">Your taste</span>
          <span className="text-[17px] font-semibold tracking-[-0.01em] md:text-[22px]">{taste.summary}</span>
        </div>
        <button type="button" onClick={onEdit} className="h-11 rounded-full px-2 text-[15px] text-white/65 hover:text-white md:px-4">
          Edit<span className="hidden md:inline"> picks</span>
        </button>
      </div>
      <ToneMeter markers={[{ value: taste.tone, label: 'You' }]} />
    </section>
  )
}
