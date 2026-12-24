import { useImageFallback } from '../../hooks/useImageFallback'
import type { Film } from '../../types'

interface HeroArtProps {
  film: Film
  /**
   * Text lies over the picture: below it on a phone, on its left from md up. Most pictures have their
   * faces in the middle, so the picture moves out of the way and its own blur fills what it leaves.
   */
  besideText?: boolean
}

/**
 * Backdrop for the hero and the title page. Shows the TMDB backdrop (on the film's color
 * while it loads), otherwise an abstract composition in the film's color.
 */
export function HeroArt({ film, besideText = false }: HeroArtProps) {
  const backdrop = useImageFallback(film.backdropUrl)
  if (backdrop.src) {
    return (
      <div aria-hidden="true" className="absolute inset-0 overflow-hidden" style={{ backgroundColor: film.color }}>
        {besideText && <img src={backdrop.src} alt="" className="absolute inset-0 size-full scale-110 object-cover blur-[40px]" />}
        <img
          src={backdrop.src}
          onError={backdrop.onError}
          alt=""
          className={besideText ? 'hero-picture absolute top-0 object-cover' : 'size-full object-cover object-[50%_22%]'}
        />
      </div>
    )
  }

  // Each layer: centered on a phone, on the right from md up.
  const layer = (mobile: string, desktop: string) =>
    `absolute left-1/2 -translate-x-1/2 rounded-full ${mobile} md:left-auto md:translate-x-0 ${desktop}`
  const glow = `radial-gradient(circle, color-mix(in oklab, ${film.color} 45%, #ff8a4c) 0%, color-mix(in oklab, ${film.color} 75%, #ff8a4c) 38%, transparent 70%)`

  return (
    <div aria-hidden="true" className="absolute inset-0 overflow-hidden" style={{ backgroundColor: film.color }}>
      <div className={layer('top-[60px] size-[520px]', 'md:top-[-120px] md:right-[-6%] md:size-[900px]')} style={{ background: glow }} />
      <div className={`${layer('top-[110px] size-[300px]', 'md:top-[70px] md:right-[calc(14%-60px)] md:size-[480px]')} border border-[#ffd6aa]/18`} />
      <div className={`${layer('top-[150px] size-[220px]', 'md:top-[130px] md:right-[14%] md:size-[360px]')} border border-[#ffd6aa]/35`} />
      <div
        className={`${layer('top-[205px] size-[110px]', 'md:top-[230px] md:right-[calc(14%+90px)] md:size-[180px]')} bg-[radial-gradient(circle,#ffe7c2_0%,#f2a65a_45%,transparent_72%)]`}
      />
    </div>
  )
}
