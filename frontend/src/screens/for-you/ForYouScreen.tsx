import { useMemo } from 'react'
import { Link } from 'react-router'
import { Hero } from '../../components/film/Hero'
import { PosterShelf } from '../../components/film/PosterShelf'
import { TasteCard } from '../../components/film/TasteCard'
import { TopPickCard } from '../../components/film/TopPickCard'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { SectionHeader } from '../../components/ui/SectionHeader'
import { withoutAnswered } from '../../data/feed'
import { usePageTitle } from '../../hooks/usePageTitle'
import { ServerError } from '../ServerError'
import { useShell } from '../Shell'
import { ForYouEmpty, ForYouNeedsFavorites, ForYouSkeleton } from './ForYouStates'

export function ForYouScreen() {
  usePageTitle()
  const { state, retry, favorites, inLibrary, neededFavorites } = useShell()
  const feed = state.status === 'ready' ? state.feed : null
  // Titles leave the page the moment they get a place in the library.
  const visible = useMemo(() => (feed ? withoutAnswered(feed, inLibrary) : null), [feed, inLibrary])
  const personal = visible?.shelves.find((s) => s.id === 'because_you_liked')
  const others = visible?.shelves.filter((s) => s !== personal) ?? []

  if (favorites.length < neededFavorites) {
    return (
      <>
        <MobileHeader title="For you" />
        <ForYouNeedsFavorites count={favorites.length} needed={neededFavorites} />
      </>
    )
  }
  return (
    <>
      <MobileHeader title="For you" />
      {state.status === 'loading' && <ForYouSkeleton />}
      {state.status === 'error' && <ServerError onRetry={retry} />}
      {(state.status === 'empty' || (visible && !visible.hero)) && <ForYouEmpty />}

      {feed && visible?.hero && (
        <main className="pb-32 md:pb-20">
          <Hero rec={visible.hero} />

          <div className="relative flex flex-col gap-10 md:-mt-10 md:gap-14">
            {personal && (
              <PosterShelf
                title={personal.title}
                action={
                  <Link to="/explore" className="flex h-11 items-center text-[15px] whitespace-nowrap text-white/70 hover:text-white">
                    Explore all
                  </Link>
                }
                items={personal.items}
              />
            )}

            <section className="flex flex-col gap-4 px-5 md:px-14">
              <SectionHeader title="Why these titles" />
              <div className="flex flex-wrap gap-5">
                <div className="flex-[1_1_340px]">
                  <TasteCard taste={feed.taste} picks={favorites} />
                </div>
                {visible.topPick && (
                  <div className="flex-[1.4_1_440px]">
                    <TopPickCard rec={visible.topPick} />
                  </div>
                )}
              </div>
            </section>

            {others.map((shelf) => (
              <PosterShelf key={shelf.id} title={shelf.title} subtitle={shelf.subtitle} items={shelf.items} />
            ))}
          </div>
        </main>
      )}
    </>
  )
}
