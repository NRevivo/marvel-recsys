import type { ReactNode } from 'react'
import type { Film } from '../../types'
import { TitleCard } from '../title/TitleCard'
import { SectionHeader } from '../ui/SectionHeader'

interface PosterShelfProps {
  title: string
  subtitle?: string
  action?: ReactNode
  /** A recommendation has a reason; a related title has none. */
  items: { film: Film; reason?: string }[]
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
          <li key={rec.film.id} className="w-[118px] shrink-0 snap-start md:w-[200px]">
            <TitleCard film={rec.film} about={rec.reason} />
          </li>
        ))}
      </ul>
    </section>
  )
}
