import { Link } from 'react-router'
import type { Film, Taste } from '../../types'
import { FROM_APP } from '../layout/navigation'
import { PosterStack } from '../ui/PosterStack'

interface TasteCardProps {
  taste: Taste
  picks: Film[]
}

/** What the page is built on: the favorites and a one-line summary of them. */
export function TasteCard({ taste, picks }: TasteCardProps) {
  return (
    <section aria-label="Your favorites" className="flex h-full flex-col justify-center gap-4 rounded-(--radius-card) bg-surface p-[18px] md:gap-7 md:rounded-[28px] md:p-7">
      <div className="flex items-center gap-3.5 md:gap-[18px]">
        <PosterStack films={picks.slice(0, 3)} />
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="text-[13px] text-white/55">Based on your favorites</span>
          <span className="text-[17px] font-semibold tracking-[-0.01em] md:text-[22px]">{taste.summary}</span>
        </div>
        <Link to="/favorites/edit" state={FROM_APP} aria-label="Edit favorites" className="flex h-11 items-center rounded-full px-2 text-[15px] text-white/70 hover:text-white md:px-4">Edit</Link>
      </div>
    </section>
  )
}
