import { Navigate, useNavigate } from 'react-router'
import { GlassButton } from '../components/ui/GlassButton'
import { Poster } from '../components/ui/Poster'
import { Skeleton } from '../components/ui/Skeleton'
import { useCatalogState } from '../data/CatalogProvider'
import { useLibrary } from '../data/LibraryProvider'
import { usePageTitle } from '../hooks/usePageTitle'
import { setWelcomeDone } from './welcome'

const WALL_SIZE = 30

/** A tilted wall of posters behind one line and one button. Works before the catalog loads. */
export function WelcomeScreen() {
  usePageTitle()
  const navigate = useNavigate()
  const go = (to: string) => {
    setWelcomeDone(true)
    navigate(to)
  }
  const { library } = useLibrary()
  const { state } = useCatalogState()
  const titles = state.status === 'ready' ? state.catalog.titles.slice(0, WALL_SIZE) : []
  // Somebody with a library is not new, for example after undoing a reset.
  if (Object.keys(library).length > 0) return <Navigate to="/" replace />
  return (
    <main className="relative flex min-h-dvh flex-col justify-end overflow-hidden">
      <div aria-hidden="true" className="absolute -top-30 -left-40 grid w-[max(700px,120vw)] -rotate-12 grid-cols-5 gap-3 md:grid-cols-8">
        {titles.map((film) => (
          <Poster key={film.id} film={film} titleSize="sm" className="aspect-[2/3] w-full" />
        ))}
        {titles.length === 0 && Array.from({ length: WALL_SIZE }, (_, i) => (
          <Skeleton key={i} className="aspect-[2/3] w-full rounded-(--radius-poster)" />
        ))}
      </div>
      <div aria-hidden="true" className="absolute inset-0 bg-[linear-gradient(to_bottom,rgb(0_0_0/0.15)_0%,rgb(0_0_0/0.35)_35%,rgb(0_0_0/0.92)_62%,#000_74%)]" />

      <div className="relative mx-auto flex w-full max-w-[480px] flex-col gap-3.5 px-6 pb-10">
        <h1 className="m-0 text-[40px] leading-[1.05] font-bold tracking-[-0.03em]">
          Find your next
          <br />
          Marvel story.
        </h1>
        <p className="m-0 text-[17px] leading-snug text-white/70">
          Tell us what you love and what you've seen. You get one good answer to what to watch next, and the reason for it.
        </p>
        <GlassButton variant="primary" size="lg" className="mt-[18px] w-full" onClick={() => go('/favorites/edit')}>
          Choose 3 favorites
        </GlassButton>
        <button type="button" onClick={() => go('/explore')} className="h-11 text-[15px] font-medium text-white/75 hover:text-white">
          Skip and explore
        </button>
        <p className="m-0 text-center text-[13px] text-white/50">Based on more than 500,000 MovieLens ratings</p>
      </div>
    </main>
  )
}
