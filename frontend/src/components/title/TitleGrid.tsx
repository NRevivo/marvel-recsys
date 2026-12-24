import type { Film } from '../../types'
import { TitleCard } from './TitleCard'

/** The one poster grid. Two columns on a phone; on wider screens as many as fit, so posters keep their size. */
export function TitleGrid({ films, showsStep }: { films: Film[]; showsStep?: boolean }) {
  return (
    <ul className="m-0 grid list-none grid-cols-2 gap-x-3.5 gap-y-4 p-0 min-[460px]:grid-cols-[repeat(auto-fill,minmax(146px,1fr))] md:gap-x-4 md:gap-y-6">
      {films.map((film) => (
        <li key={film.id} className="min-w-0"><TitleCard film={film} showsStep={showsStep} /></li>
      ))}
    </ul>
  )
}
