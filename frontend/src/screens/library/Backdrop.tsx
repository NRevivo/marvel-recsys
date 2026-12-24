import { useImageFallback } from '../../hooks/useImageFallback'
import type { Film } from '../../types'

/** The latest title of the collection as light behind the page, too soft to read as a picture. */
export function Backdrop({ film }: { film?: Film }) {
  const { src, onError } = useImageFallback(film?.backdropUrl)
  if (!film) return null
  return (
    <div aria-hidden="true" key={film.id} className="absolute inset-x-0 top-0 h-[460px] animate-[fade-in_0.6s] overflow-hidden md:h-[640px]">
      <div className="absolute inset-0 opacity-50" style={{ backgroundColor: film.color }} />
      {src && <img src={src} onError={onError} alt="" className="absolute inset-0 size-full scale-125 object-cover opacity-45 blur-[56px]" />}
      <div className="absolute inset-0 bg-[linear-gradient(to_bottom,rgb(0_0_0/0.45),rgb(0_0_0/0.62)_45%,#000)]" />
    </div>
  )
}
