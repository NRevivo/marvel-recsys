import type { Film } from '../../types'
import { TitleCard } from '../title/TitleCard'

/** Poster grid of titles, each with its name, its place in the library and one button. */
export function FilmGrid({ films }: { films: Film[] }) {
  return (
    <ul className="m-0 grid list-none grid-cols-3 gap-x-2.5 gap-y-5 p-0 sm:grid-cols-4 md:grid-cols-5 md:gap-x-5 md:gap-y-7 lg:grid-cols-6">
      {films.map((film) => (
        <li key={film.id} className="min-w-0"><TitleCard film={film} /></li>
      ))}
    </ul>
  )
}
