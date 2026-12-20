import type { Film } from '../../types'

interface PosterProps {
  film: Film
  /** Size and radius come from the caller, e.g. "w-[118px] h-[177px]". */
  className?: string
  /** Print the title on the art. Off when the title is shown below instead. */
  showTitle?: boolean
  titleSize?: 'sm' | 'md' | 'lg'
}

const titleClass = {
  sm: 'text-sm left-[9px] right-[9px] bottom-[9px]',
  md: 'text-[17px] left-2.5 right-2.5 bottom-2.5',
  lg: 'text-[22px] left-3.5 right-3.5 bottom-3.5',
}

/**
 * Film artwork. Uses the TMDB poster when we have one; until then a
 * typographic card in the film's color (the fallback from SPEC 10.2).
 */
export function Poster({ film, className = '', showTitle = true, titleSize = 'md' }: PosterProps) {
  return (
    <span
      className={`relative block overflow-hidden rounded-(--radius-poster) shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.14)] ${className}`}
      style={{ backgroundColor: film.color }}
    >
      {film.posterUrl ? (
        <img src={film.posterUrl} alt="" className="absolute inset-0 size-full object-cover" />
      ) : (
        showTitle && (
          <span
            aria-hidden="true"
            className={`absolute leading-[1.05] font-extrabold tracking-[-0.02em] text-white/90 ${titleClass[titleSize]}`}
          >
            {film.title}
          </span>
        )
      )}
    </span>
  )
}
