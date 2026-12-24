import type { Recommendation } from '../../types'
import { FilmActions, type FilmActionHandlers } from './FilmActions'
import { HeroArt } from './HeroArt'

interface HeroProps extends FilmActionHandlers {
  rec: Recommendation
}

/** Featured top recommendation. Centered on mobile, left-aligned on desktop. */
export function Hero({ rec, ...actions }: HeroProps) {
  const { film } = rec
  return (
    <section aria-label="Top recommendation" className="relative h-[580px] md:h-[680px]">
      <HeroArt film={film} />
      <div aria-hidden="true" className="absolute inset-0 hidden bg-[linear-gradient(90deg,rgb(0_0_0/0.75)_0%,rgb(0_0_0/0.25)_45%,transparent_70%)] md:block" />
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[330px] bg-[linear-gradient(to_bottom,transparent_0%,rgb(0_0_0/0.55)_45%,#000_100%)] md:h-[260px]" />

      <div className="absolute inset-x-6 bottom-[90px] flex flex-col items-center gap-1.5 text-center md:inset-x-14 md:bottom-24 md:max-w-[560px] md:items-start md:gap-2.5 md:text-left">
        <p className="m-0 text-[13px] font-medium text-white/72 md:text-[15px]">{rec.reason}</p>
        <h1 className="m-0 text-[46px] leading-none font-bold tracking-[-0.03em] md:text-[clamp(44px,6vw,72px)]">{film.title}</h1>
        <p className="m-0 text-[13px] text-white/60 md:text-[15px]">
          {film.year} · <span className="hidden md:inline">{film.runtime} · </span>
          {film.genres.join(', ')}
        </p>
        {film.blurb && <p className="m-0 mt-1 hidden text-[17px] leading-normal text-white/80 md:line-clamp-3">{film.blurb}</p>}
        <div className="mt-3.5 md:mt-4">
          <FilmActions title={film.title} {...actions} />
        </div>
      </div>
    </section>
  )
}
