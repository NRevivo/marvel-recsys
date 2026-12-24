import type { ReactNode } from 'react'
import { GlassButton } from '../../components/ui/GlassButton'
import { Poster } from '../../components/ui/Poster'
import { Icon } from '../../components/ui/Icon'
import { Skeleton } from '../../components/ui/Skeleton'
import { StateMessage } from '../../components/ui/StateMessage'
import { useCatalog } from '../../data/CatalogProvider'

/** Same layout as the loaded page, so nothing jumps when content arrives. */
export function ForYouSkeleton() {
  return (
    <div aria-busy="true">
      <span role="status" className="sr-only">Loading your films</span>
      <div className="relative h-[580px] md:h-[680px]">
        <Skeleton className="absolute! inset-0 bg-[#111113]!" />
        <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[260px] bg-[linear-gradient(to_bottom,transparent,#000)]" />
        <div className="absolute inset-x-6 bottom-[90px] flex flex-col items-center gap-3 md:inset-x-14 md:bottom-24 md:items-start">
          <Skeleton className="h-3 w-[220px] rounded-md" />
          <Skeleton className="h-9 w-[170px] rounded-[10px] md:h-16 md:w-[320px]" />
          <Skeleton className="h-3 w-[140px] rounded-md" />
          <div className="mt-2.5 flex gap-3">
            <Skeleton className="size-[50px] rounded-full md:hidden" />
            <Skeleton className="h-[50px] w-[130px] rounded-full" />
            <Skeleton className="size-[50px] rounded-full" />
          </div>
        </div>
      </div>
      <div className="flex flex-col gap-3.5 px-5 md:px-14">
        <Skeleton className="h-5 w-[130px] rounded-md" />
        <div className="flex gap-3 overflow-hidden md:gap-5">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-[177px] w-[118px] shrink-0 rounded-(--radius-poster) md:h-[300px] md:w-[200px]" />
          ))}
        </div>
      </div>
    </div>
  )
}

function CenteredState({ children }: { children: ReactNode }) {
  return <div className="flex min-h-dvh items-center px-10 pt-16 pb-32">{children}</div>
}

export function ForYouError({ onRetry }: { onRetry: () => void }) {
  return (
    <CenteredState>
      <StateMessage
        role="alert"
        visual={
          <span className="flex size-[76px] items-center justify-center rounded-full bg-surface text-white/80">
            <Icon name="cloudAlert" size={34} strokeWidth={1.6} />
          </span>
        }
        title="Can't reach the server"
        body="Your picks are saved. Check your connection and try again."
        actions={<GlassButton variant="primary" onClick={onRetry}>Try again</GlassButton>}
        footnote="The server sleeps when nobody uses it. The first request can take up to 30 seconds."
      />
    </CenteredState>
  )
}

export function ForYouEmpty({ onAddPicks, onShowSkipped }: { onAddPicks: () => void; onShowSkipped: () => void }) {
  const { byId, titles } = useCatalog()
  const fan = ['tt2015381', 'tt3480822', 'tt1431045'].map((id, i) => byId.get(id) ?? titles[i])
  return (
    <CenteredState>
      <StateMessage
        visual={
          <div aria-hidden="true" className="relative h-24 w-[120px]">
            <Poster film={fan[0]} showTitle={false} className="absolute! top-3 left-1 h-[78px] w-[52px] -rotate-10 rounded-[9px]! opacity-55" />
            <Poster film={fan[2]} showTitle={false} className="absolute! top-3 right-1 h-[78px] w-[52px] rotate-10 rounded-[9px]! opacity-55" />
            <span className="absolute top-1 left-[34px] h-[78px] w-[52px] shadow-[0_10px_24px_rgb(0_0_0/0.6)]">
              <Poster film={fan[1]} showTitle={false} className="size-full rounded-[9px]!" />
              <span className="absolute inset-0 flex items-center justify-center rounded-[9px] bg-black/45 text-white/85">
                <Icon name="check" size={22} strokeWidth={2.2} />
              </span>
            </span>
          </div>
        }
        title="You've seen every pick"
        body="Add a few more films you love and we'll find new ones to match."
        actions={
          <>
            <GlassButton variant="primary" onClick={onAddPicks}>Add more picks</GlassButton>
            <button type="button" onClick={onShowSkipped} className="h-11 text-[15px] font-medium text-white/65 hover:text-white">
              Show the ones I skipped
            </button>
          </>
        }
      />
    </CenteredState>
  )
}
