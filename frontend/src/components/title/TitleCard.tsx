import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useLibrary } from '../../data/LibraryProvider'
import type { Film } from '../../types'
import { Poster } from '../ui/Poster'
import { TitleLine } from './Rating'
import { TitleButton } from './TitleButton'

interface TitleCardProps {
  film: Film
  /** Replaces the line under the name. */
  line?: ReactNode
  /** Said after the title by screen readers, e.g. why it is recommended. */
  about?: string
  posterClass?: string
}

/** A title in any grid or shelf: poster, name, one line and one button. Nothing sits on the artwork. */
export function TitleCard({ film, line, about, posterClass = '' }: TitleCardProps) {
  const isDimmed = useLibrary().markOf(film.id) === 'notInterested'
  return (
    <article className="flex h-full min-w-0 flex-col">
      <Link to={`/title/${film.id}`} aria-label={[film.title, film.year, about].filter(Boolean).join(', ')} className="group block rounded-(--radius-poster)">
        <Poster
          film={film}
          showTitle={false}
          className={`aspect-[2/3] w-full transition-[transform,box-shadow,opacity] duration-250 ease-apple group-hover:-translate-y-1 group-hover:shadow-[0_20px_40px_rgb(0_0_0/0.7)] group-active:scale-[0.98] ${isDimmed ? 'opacity-45' : ''} ${posterClass}`}
        />
        <span className="mt-2 line-clamp-2 text-[13px] leading-snug font-semibold md:text-[15px]">{film.title}</span>
      </Link>
      <div className="mt-auto flex items-center justify-between gap-1 text-xs text-white/65 md:text-[13px]">
        {line ?? <TitleLine film={film} />}
        <TitleButton film={film} className="-mr-1" />
      </div>
    </article>
  )
}
