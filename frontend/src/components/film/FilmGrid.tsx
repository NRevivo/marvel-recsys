import type { Film } from '../../types'
import { Poster } from '../ui/Poster'

interface FilmGridProps {
  films: Film[]
  onOpen: (film: Film) => void
  /** dense: smaller posters, more per row (My picks). */
  density?: 'regular' | 'dense'
}

const columns = {
  regular: 'grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6',
  dense: 'grid-cols-4 sm:grid-cols-5 md:grid-cols-7 lg:grid-cols-8',
}

/** Poster grid with a caption under each film. Opens the detail sheet on tap. */
export function FilmGrid({ films, onOpen, density = 'regular' }: FilmGridProps) {
  return (
    <ul className={`m-0 grid list-none gap-x-2.5 gap-y-4 p-0 md:gap-x-5 md:gap-y-6 ${columns[density]}`}>
      {films.map((film) => (
        <li key={film.id}>
          <button
            type="button"
            onClick={() => onOpen(film)}
            aria-label={`${film.title}, ${film.year}`}
            className="group flex w-full flex-col gap-1.5 text-left"
          >
            <Poster
              film={film}
              titleSize={density === 'dense' ? 'sm' : 'md'}
              showTitle={density === 'regular'}
              className="aspect-[2/3] w-full transition-[transform,box-shadow] duration-250 ease-apple group-hover:scale-105 group-hover:shadow-[0_20px_40px_rgb(0_0_0/0.7)] group-active:scale-[0.97]"
            />
            <span className="truncate text-xs text-white/55 md:text-sm">
              {density === 'dense' ? film.title : `${film.year} · ${film.kind === 'series' ? 'Series' : (film.genres[0] ?? 'Film')}`}
            </span>
          </button>
        </li>
      ))}
    </ul>
  )
}
