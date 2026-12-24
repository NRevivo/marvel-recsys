import { useState } from 'react'
import { SearchNoResults } from '../../components/film/SearchNoResults'
import { GlassButton } from '../../components/ui/GlassButton'
import { SearchField } from '../../components/ui/SearchField'
import { Skeleton } from '../../components/ui/Skeleton'
import { useCatalog } from '../../data/CatalogProvider'
import { PickCard } from './PickCard'

interface OnboardingScreenProps {
  picks: string[]
  minPicks: number
  onChange: (picks: string[]) => void
  onBack: () => void
  onDone: () => void
}

/** Same grid as the loaded screen, shown while the catalog loads. */
export function OnboardingSkeleton() {
  return (
    <main aria-busy="true" className="mx-auto min-h-dvh max-w-[760px] px-5 pt-4 pb-40">
      <span role="status" className="sr-only">Loading films</span>
      <Skeleton className="size-11 rounded-full" />
      <Skeleton className="mt-4 h-9 w-[260px] rounded-[10px]" />
      <Skeleton className="mt-2 h-4 w-[300px] max-w-full rounded-md" />
      <Skeleton className="mt-5 h-11 rounded-full" />
      <div className="mt-5 grid grid-cols-3 gap-x-2.5 gap-y-4 sm:grid-cols-4 md:grid-cols-5">
        {Array.from({ length: 15 }, (_, i) => (
          <Skeleton key={i} className="aspect-[2/3] w-full rounded-(--radius-poster)" />
        ))}
      </div>
    </main>
  )
}

export function OnboardingScreen({ picks, minPicks, onChange, onBack, onDone }: OnboardingScreenProps) {
  const { films } = useCatalog()
  const [query, setQuery] = useState('')
  const q = query.trim().toLowerCase()
  const results = q ? films.filter((f) => f.title.toLowerCase().includes(q)) : films
  const ready = picks.length >= minPicks

  const toggle = (id: string) => onChange(picks.includes(id) ? picks.filter((p) => p !== id) : [...picks, id])

  return (
    <main className="mx-auto min-h-dvh max-w-[760px] px-5 pt-4 pb-40">
      <GlassButton icon="back" aria-label="Back" size="sm" className="size-11!" onClick={onBack} />

      <div className="mt-4 flex flex-col gap-1.5">
        <h1 className="m-0 text-[30px] leading-tight font-bold tracking-[-0.025em]">Pick 3 films you love</h1>
        <p className="m-0 text-[15px] text-white/60">More picks, better matches. You can change them later.</p>
      </div>

      <div className="mt-5">
        <SearchField label="Search films" placeholder="Search films" value={query} onChange={setQuery} />
      </div>

      {results.length > 0 ? (
        <div className="mt-5 grid grid-cols-3 gap-x-2.5 gap-y-4 sm:grid-cols-4 md:grid-cols-5">
          {results.map((film) => (
            <PickCard key={film.id} film={film} selected={picks.includes(film.id)} onToggle={() => toggle(film.id)} />
          ))}
        </div>
      ) : (
        <SearchNoResults query={query} onSuggest={setQuery} />
      )}

      <div aria-hidden="true" className="pointer-events-none fixed inset-x-0 bottom-0 h-[170px] bg-[linear-gradient(to_bottom,transparent,rgb(0_0_0/0.85)_60%)]" />
      <div className="glass fixed inset-x-5 bottom-[max(22px,env(safe-area-inset-bottom))] mx-auto flex h-[68px] max-w-[720px] items-center justify-between gap-3 rounded-full py-1.5 pr-1.5 pl-[22px]">
        <span aria-live="polite" className="text-[15px] font-semibold">
          {ready ? `${picks.length} picked. Nice.` : `${picks.length} of ${minPicks} picked`}
        </span>
        <GlassButton variant="primary" size="lg" disabled={!ready} onClick={onDone}>Continue</GlassButton>
      </div>
    </main>
  )
}
