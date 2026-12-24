import { useImageFallback } from '../../hooks/useImageFallback'
import type { CSSProperties } from 'react'
import type { Film } from '../../types'

interface PosterProps {
  film: Film
  /** Size and radius come from the caller, e.g. "w-[118px] h-[177px]". */
  className?: string
  /** Print the title on the art. Off when the title is shown below instead. */
  showTitle?: boolean
  titleSize?: 'sm' | 'md' | 'lg'
  /** Extra inline style, e.g. position and size in PosterStack. */
  style?: CSSProperties
}

const titleClass = {
  sm: 'text-sm left-[9px] right-[9px] bottom-[9px]',
  md: 'text-[17px] left-2.5 right-2.5 bottom-2.5',
  lg: 'text-[22px] left-3.5 right-3.5 bottom-3.5',
}

/**
 * Film artwork: the TMDB poster, or a typographic card in the film's color when there is no
 * poster or it fails to load.
 */
export function Poster({ film, className = '', showTitle = true, titleSize = 'md', style }: PosterProps) {
  const poster = useImageFallback(film.posterUrl)
  return (
    <span
      className={`relative block overflow-hidden rounded-(--radius-poster) shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.14)] ${className}`}
      style={{ backgroundColor: film.color, ...style }}
    >
      {poster.src ? (
        <img
          src={poster.src}
          onError={poster.onError}
          alt=""
          loading="lazy"
          decoding="async"
          className="absolute inset-0 size-full object-cover"
        />
      ) : (
        showTitle && (
          <span
            aria-hidden="true"
            className={`absolute text-left leading-[1.05] font-extrabold tracking-[-0.02em] text-white/90 ${titleClass[titleSize]}`}
          >
            {film.title}
          </span>
        )
      )}
    </span>
  )
}
