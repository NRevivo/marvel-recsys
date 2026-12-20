import { useMemo } from 'react'
import { Hero } from '../../components/film/Hero'
import { PosterShelf } from '../../components/film/PosterShelf'
import { TasteCard } from '../../components/film/TasteCard'
import { TopPickCard } from '../../components/film/TopPickCard'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { SectionHeader } from '../../components/ui/SectionHeader'
import type { FeedState, Film, ForYouFeed, Recommendation } from '../../types'
import { ForYouEmpty, ForYouError, ForYouSkeleton } from './ForYouStates'

interface ForYouScreenProps {
  state: FeedState
  picks: Film[]
  /** Films the user already answered; they leave the rows right away. */
  answered: Set<string>
  onRetry: () => void
  onLike: (film: Film) => void
  onDismiss: (film: Film) => void
  onOpen: (rec: Recommendation) => void
  onEditPicks: () => void
  onShowSkipped: () => void
  onBrowse: () => void
  onProfile: () => void
}

export function ForYouScreen(props: ForYouScreenProps) {
  const { state, picks, answered, onRetry, onLike, onDismiss, onOpen, onEditPicks, onShowSkipped, onBrowse, onProfile } = props
  const feed = state.status === 'ready' ? state.feed : null
  const visible = useMemo(() => (feed ? withoutAnswered(feed, answered) : null), [feed, answered])

  const handlers = (rec: Recommendation) => ({
    onLike: () => onLike(rec.film),
    onDismiss: () => onDismiss(rec.film),
    onDetails: () => onOpen(rec),
  })

  return (
    <>
      <MobileHeader title="For you" onProfile={onProfile} />
      {state.status === 'loading' && <ForYouSkeleton />}
      {state.status === 'error' && <ForYouError onRetry={onRetry} />}
      {(state.status === 'empty' || (visible && !visible.hero)) && (
        <ForYouEmpty onAddPicks={onEditPicks} onShowSkipped={onShowSkipped} />
      )}

      {feed && visible?.hero && (
        <main className="pb-32 md:pb-20">
          <Hero rec={visible.hero} {...handlers(visible.hero)} />

          <div className="relative flex flex-col gap-10 md:-mt-10 md:gap-14">
            {visible.sameStyle.length > 0 && (
              <PosterShelf
                title="Same style"
                action={
                  <button type="button" onClick={onBrowse} className="text-[15px] text-white/60 hover:text-white">
                    See all
                  </button>
                }
                items={visible.sameStyle}
                onOpen={onOpen}
              />
            )}

            <section className="flex flex-col gap-4 px-5 md:px-14">
              <SectionHeader title="Why we picked these" />
              <div className="flex flex-wrap gap-5">
                <div className="flex-[1_1_340px]">
                  <TasteCard taste={feed.taste} picks={picks} onEdit={onEditPicks} />
                </div>
                {visible.topPick && (
                  <div className="flex-[1.4_1_440px]">
                    <TopPickCard rec={visible.topPick} {...handlers(visible.topPick)} />
                  </div>
                )}
              </div>
            </section>

            {visible.somethingDifferent.length > 0 && (
              <PosterShelf
                title="Something different"
                subtitle="Darker, still a lot of action"
                items={visible.somethingDifferent}
                onOpen={onOpen}
              />
            )}
          </div>
        </main>
      )}
    </>
  )
}

/**
 * Drops answered films. If the hero or top pick was answered, the next
 * "Same style" film moves up so the page never shows a hole.
 */
function withoutAnswered(feed: ForYouFeed, answered: Set<string>) {
  const keep = (r: Recommendation) => !answered.has(r.film.id)
  const queue = [feed.hero, feed.topPick, ...feed.sameStyle].filter(keep)
  const hero = queue[0]
  const topPick = queue.find((r) => r.film.id !== hero?.film.id)
  const used = new Set([hero?.film.id, topPick?.film.id])
  return {
    hero,
    topPick,
    sameStyle: feed.sameStyle.filter((r) => keep(r) && !used.has(r.film.id)),
    somethingDifferent: feed.somethingDifferent.filter(keep),
  }
}
