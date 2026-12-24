import { GlassButton } from '../components/ui/GlassButton'
import { Poster } from '../components/ui/Poster'
import { Skeleton } from '../components/ui/Skeleton'
import { useCatalogState } from '../data/CatalogProvider'

interface IntroScreenProps {
  onStart: () => void
}

const WALL_SIZE = 30

/** A tilted wall of posters behind one line and one button. Works before the catalog loads. */
export function IntroScreen({ onStart }: IntroScreenProps) {
  const { state } = useCatalogState()
  const titles = state.status === 'ready' ? state.catalog.titles.slice(0, WALL_SIZE) : []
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
          Marvel film.
        </h1>
        <p className="m-0 text-[17px] leading-snug text-white/70">
          Pick 3 films you love. We'll use them, and what other fans rated high, to find the next one.
        </p>
        <GlassButton variant="primary" size="lg" className="mt-[18px] w-full" onClick={onStart}>
          Get started
        </GlassButton>
        <p className="m-0 text-center text-[13px] text-white/50">Based on more than 500,000 MovieLens ratings</p>
      </div>
    </main>
  )
}
