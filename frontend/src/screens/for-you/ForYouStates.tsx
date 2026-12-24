import { Link } from 'react-router'
import { FROM_APP } from '../../components/layout/navigation'
import { CenteredState } from '../../components/ui/CenteredState'
import { GhostPosters } from '../../components/ui/GhostPosters'
import { LinkButton } from '../../components/ui/LinkButton'
import { Skeleton } from '../../components/ui/Skeleton'
import { StateMessage } from '../../components/ui/StateMessage'

/** Same layout as the loaded page, so nothing jumps when content arrives. */
export function ForYouSkeleton() {
  return (
    <div aria-busy="true">
      <span role="status" className="sr-only">Loading your films</span>
      <div className="relative h-[640px] md:h-[680px]">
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

/** Personal recommendations need a few favorites; until then the page asks for them. */
export function ForYouNeedsFavorites({ count, needed }: { count: number; needed: number }) {
  const left = needed - count
  return (
    <CenteredState>
      <StateMessage
        visual={<GhostPosters icon="heart" />}
        title={count === 0 ? 'Start with what you love' : `${left} more to go`}
        body={
          count === 0
            ? `Choose ${needed} favorites and this page finds what to watch next, with the reason for each title.`
            : `You have ${count} ${count === 1 ? 'favorite' : 'favorites'}. Add ${left} more and this page can recommend from them.`
        }
        actions={
          <>
            <LinkButton to="/favorites/edit" state={FROM_APP}>Choose favorites</LinkButton>
            <Link to="/explore" className="flex h-11 items-center text-[15px] font-medium text-white/70 hover:text-white">Explore everything</Link>
          </>
        }
      />
    </CenteredState>
  )
}

export function ForYouEmpty() {
  return (
    <CenteredState>
      <StateMessage
        visual={<GhostPosters icon="check" />}
        title="You've been through everything"
        body="Every title is in your library now. Bring some back from Not interested, or wait for the next release."
        actions={
          <>
            <LinkButton to="/library/not-interested">See Not interested</LinkButton>
            <Link to="/library/watchlist" className="flex h-11 items-center text-[15px] font-medium text-white/70 hover:text-white">Open my Watchlist</Link>
          </>
        }
      />
    </CenteredState>
  )
}
