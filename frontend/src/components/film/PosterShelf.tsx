import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { Recommendation } from '../../types'
import { Poster } from '../ui/Poster'
import { SectionHeader } from '../ui/SectionHeader'

interface PosterShelfProps {
  title: string
  subtitle?: string
  action?: ReactNode
  items: Recommendation[]
}

/**
 * Horizontal row of posters. The first card lines up with the page margin and
 * the next one peeks in, so it is clear the row scrolls.
 */
export function PosterShelf({ title, subtitle, action, items }: PosterShelfProps) {
  return (
    <section className="flex flex-col gap-1">
      <SectionHeader title={title} subtitle={subtitle} action={action} className="px-5 md:px-14" />
      <ul className="no-scrollbar m-0 flex list-none snap-x gap-3 overflow-x-auto px-5 pt-3 pb-7 scroll-px-5 md:gap-5 md:px-14 md:scroll-px-14">
        {items.map((rec) => (
          <li key={rec.film.id} className="shrink-0 snap-start">
            <Link
              to={`/title/${rec.film.id}`}
              aria-label={`${rec.film.title}, ${rec.reason}`}
              className="group flex w-[118px] flex-col gap-2 md:w-[200px] md:gap-2.5"
            >
              <Poster
                film={rec.film}
                className="h-[177px] w-full transition-[transform,box-shadow] duration-250 ease-apple group-hover:scale-105 group-hover:shadow-[0_24px_48px_rgb(0_0_0/0.7)] group-active:scale-[0.97] md:h-[300px] md:rounded-2xl"
                titleSize="md"
              />
              <span className="text-[13px] text-white/60 md:text-sm md:text-white/55">
                {rec.film.year} · {rec.film.kind === 'series' ? 'Series' : 'Film'}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
