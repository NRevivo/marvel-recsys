import type { Film } from '../../types'

interface PosterStackProps {
  films: Film[]
  /** Width of one mini poster in px; height follows the 2:3 ratio. */
  size?: number
}

/** Overlapping mini posters, used for "your picks". */
export function PosterStack({ films, size = 34 }: PosterStackProps) {
  const step = size / 2
  const height = size * 1.5
  return (
    <div aria-hidden="true" className="relative shrink-0" style={{ width: size + step * (films.length - 1), height }}>
      {films.map((f, i) => (
        <span
          key={f.id}
          className="absolute top-0 rounded-[7px] ring-2 ring-surface"
          style={{ left: i * step, width: size, height, backgroundColor: f.color }}
        />
      ))}
    </div>
  )
}
