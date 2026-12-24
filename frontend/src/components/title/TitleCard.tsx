import { useState } from 'react'
import { Link } from 'react-router'
import { useLibrary } from '../../data/LibraryProvider'
import type { Film } from '../../types'
import { Poster } from '../ui/Poster'
import { LeadButton } from './ActionButton'
import { HoverActions } from './HoverActions'
import { TitleLine } from './Rating'
import { TitleButton } from './TitleButton'

interface TitleCardProps {
  film: Film
  /** Said after the title by screen readers, e.g. why it is recommended. */
  about?: string
  /** For a list with one obvious next step: a button for it on touch screens, which have no hover. */
  showsStep?: boolean
}

/** A title in any grid or shelf: poster, name, one line and one button. */
export function TitleCard({ film, about, showsStep = false }: TitleCardProps) {
  const isDimmed = useLibrary().markOf(film.id) === 'notInterested'
  const [isHovered, setIsHovered] = useState(false)
  return (
    <article
      className="relative flex h-full min-w-0 flex-col"
      onPointerEnter={(event) => event.pointerType === 'mouse' && setIsHovered(true)}
      onPointerLeave={() => setIsHovered(false)}
    >
      <Link to={`/title/${film.id}`} aria-label={[film.title, film.year, about].filter(Boolean).join(', ')} className="group block rounded-(--radius-poster)">
        <Poster
          film={film}
          showTitle={false}
          className={`aspect-[2/3] w-full transition-[transform,box-shadow,opacity] duration-250 ease-apple group-active:scale-[0.98] ${isHovered ? 'shadow-[0_0_0_2px_rgb(255_255_255/0.55)]!' : ''} ${isDimmed && !isHovered ? 'opacity-45' : ''}`}
        />
        <span className="mt-2 line-clamp-2 text-[14px] leading-snug font-semibold">{film.title}</span>
      </Link>
      {isHovered && (
        <div className="pointer-events-none absolute inset-x-0 top-0 flex aspect-[2/3] items-end"><HoverActions film={film} /></div>
      )}
      <div className="mt-auto flex items-center justify-between gap-1 text-[13px] text-white/65">
        <TitleLine film={film} />
        <TitleButton film={film} className="-mr-1" />
      </div>
      {showsStep && <div className="hidden pt-1 pointer-coarse:grid"><LeadButton film={film} size="bar" /></div>}
    </article>
  )
}
