import { GlassButton } from '../components/ui/GlassButton'
import { Poster } from '../components/ui/Poster'
import { catalog } from '../data/catalog'

interface IntroScreenProps {
  onStart: () => void
}

/** A tilted wall of posters behind one line and one button. */
export function IntroScreen({ onStart }: IntroScreenProps) {
  const wall = [...catalog, ...catalog].slice(0, 30)
  return (
    <main className="relative flex min-h-dvh flex-col justify-end overflow-hidden">
      <div aria-hidden="true" className="absolute -top-30 -left-40 grid w-[max(700px,120vw)] -rotate-12 grid-cols-5 gap-3 md:grid-cols-8">
        {wall.map((film, i) => (
          <Poster key={`${film.id}-${i}`} film={film} titleSize="sm" className="aspect-[2/3] w-full" />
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
          Pick 3 films you love. We'll match them with what fans like you watched next.
        </p>
        <GlassButton variant="primary" size="lg" className="mt-[18px] w-full" onClick={onStart}>
          Get started
        </GlassButton>
        <p className="m-0 text-center text-[13px] text-white/50">Based on 32 million MovieLens ratings</p>
      </div>
    </main>
  )
}
