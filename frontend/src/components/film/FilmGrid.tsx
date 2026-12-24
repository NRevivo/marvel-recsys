import { Link } from 'react-router'
import { useLibrary } from '../../data/LibraryProvider'
import type { Film } from '../../types'
import { Poster } from '../ui/Poster'
import { MARK_LABEL, MarkBadge } from './MarkBadge'

interface FilmGridProps {
  films: Film[]
  /** Off where every title has the same mark, as in a collection. */
  showMarks?: boolean
}

/** Poster grid with a caption under each title. Every poster leads to the title's page. */
export function FilmGrid({ films, showMarks = true }: FilmGridProps) {
  const { markOf } = useLibrary()
  return (
    <ul className="m-0 grid list-none grid-cols-3 gap-x-2.5 gap-y-4 p-0 sm:grid-cols-4 md:grid-cols-5 md:gap-x-5 md:gap-y-6 lg:grid-cols-6">
      {films.map((film) => {
        const mark = showMarks ? markOf(film.id) : undefined
        return (
          <li key={film.id}>
            <Link
              to={`/title/${film.id}`}
              aria-label={`${film.title}, ${film.year}${mark ? `, ${MARK_LABEL[mark]}` : ''}`}
              className="group flex w-full flex-col gap-1.5"
            >
              <span className="relative block transition-transform duration-250 ease-apple group-hover:scale-105 group-active:scale-[0.97]">
                <Poster
                  film={film}
                  className={`aspect-[2/3] w-full transition-shadow group-hover:shadow-[0_20px_40px_rgb(0_0_0/0.7)] ${mark === 'notInterested' ? 'opacity-45' : ''}`}
                />
                {mark && <MarkBadge mark={mark} />}
              </span>
              <span className="truncate text-xs text-white/60 md:text-sm">
                {film.year} · {film.kind === 'series' ? 'Series' : 'Film'}
              </span>
            </Link>
          </li>
        )
      })}
    </ul>
  )
}
