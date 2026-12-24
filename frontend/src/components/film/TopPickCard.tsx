import { Link } from 'react-router'
import { isWatched } from '../../data/library'
import { useLibrary } from '../../data/LibraryProvider'
import type { Recommendation } from '../../types'
import { Poster } from '../ui/Poster'
import { LeadButton } from '../title/ActionButton'
import { TitleLine } from '../title/Rating'
import { TitleButton } from '../title/TitleButton'

/** A second recommendation with its full explanation, its next step and the title button. */
export function TopPickCard({ rec }: { rec: Recommendation }) {
  const { film } = rec
  const { markOf } = useLibrary()
  return (
    <article className="flex h-full gap-4 md:gap-6 md:rounded-[28px] md:bg-surface md:p-5">
      <Link to={`/title/${film.id}`} aria-label={`${film.title}, details`} className="shrink-0">
        <Poster film={film} showTitle={false} className="h-[180px] w-[120px] shadow-[0_14px_30px_rgb(0_0_0/0.55)] md:h-[210px] md:w-[140px]" />
      </Link>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5 md:py-2">
        <span className="text-xs font-semibold text-white/70 md:text-[13px]">Top pick</span>
        <h3 className="m-0 text-[19px] leading-tight font-bold tracking-[-0.015em] md:text-[26px]">{film.title}</h3>
        <span className="text-[13px] text-white/55 md:text-sm">{film.year} · {film.runtime}</span>
        {rec.explanation && <p className="m-0 mt-1 text-sm leading-relaxed text-white/80 md:text-base">{rec.explanation}</p>}
        <div className="mt-auto flex flex-wrap items-center gap-2 pt-2">
          <LeadButton film={film} />
          {isWatched(markOf(film.id)) && <TitleLine film={film} />}
          <TitleButton film={film} />
        </div>
      </div>
    </article>
  )
}
