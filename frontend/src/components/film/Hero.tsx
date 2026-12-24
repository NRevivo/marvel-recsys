import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { Recommendation } from '../../types'
import { HeroArt } from './HeroArt'
import { TitleBar } from '../title/TitleBar'

interface HeroProps {
  rec: Recommendation
  /** Set once the visitor answered: the title stays until they move on. */
  onNext?: () => void
  /** The visitor asked for this title, so the focus comes to it. */
  takesFocus?: boolean
}

/** The main recommendation. Centered on mobile, left-aligned on desktop. */
export function Hero({ rec, onNext, takesFocus = false }: HeroProps) {
  const { film } = rec
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    if (takesFocus) heading.current?.focus({ preventScroll: true })
  }, [takesFocus])
  return (
    <section aria-label="Top recommendation" className="relative h-[640px] animate-[fade-in_0.35s] md:h-[720px]">
      <HeroArt film={film} />
      <div aria-hidden="true" className="absolute inset-0 hidden bg-[linear-gradient(90deg,rgb(0_0_0/0.75)_0%,rgb(0_0_0/0.25)_45%,transparent_70%)] md:block" />
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[500px] bg-[linear-gradient(to_bottom,transparent_0%,rgb(0_0_0/0.62)_38%,rgb(0_0_0/0.86)_70%,#000_100%)] md:h-[320px]" />

      <div className="absolute inset-x-5 bottom-7 flex flex-col items-center gap-1.5 text-center md:inset-x-14 md:bottom-20 md:max-w-[600px] md:items-start md:gap-2.5 md:text-left">
        <p className="m-0 text-[15px] font-semibold text-white/90 md:text-[17px]">{rec.reason}</p>
        <h1 ref={heading} tabIndex={-1} className="m-0 text-[40px] leading-none text-balance outline-none font-bold tracking-[-0.03em] md:text-[clamp(44px,6vw,72px)]">
          <Link to={`/title/${film.id}`} className="underline-offset-8 hover:underline hover:decoration-2">{film.title}</Link>
        </h1>
        <p className="m-0 text-[13px] text-white/75 md:text-[15px]">
          {film.year} · <span className="hidden md:inline">{film.runtime} · </span>
          {film.genres.join(', ')}
        </p>
        {film.blurb && <p className="m-0 mt-1 hidden text-[17px] leading-normal text-white/80 md:line-clamp-3">{film.blurb}</p>}
        <div className="mt-3 w-full text-left">
          <TitleBar film={film} onNext={onNext} />
        </div>
      </div>
    </section>
  )
}
