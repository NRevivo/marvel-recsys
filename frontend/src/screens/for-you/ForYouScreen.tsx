import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router'
import { Hero } from '../../components/film/Hero'
import { PosterShelf } from '../../components/film/PosterShelf'
import { TasteCard } from '../../components/film/TasteCard'
import { TopPickCard } from '../../components/film/TopPickCard'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { SectionHeader } from '../../components/ui/SectionHeader'
import { withoutAnswered } from '../../data/feed'
import { usePageTitle } from '../../hooks/usePageTitle'
import { useSteady } from '../../hooks/useSteady'
import { ServerError } from '../ServerError'
import { useShell } from '../Shell'
import { ForYouEmpty, ForYouNeedsFavorites, ForYouSkeleton } from './ForYouStates'

export function ForYouScreen() {
  usePageTitle()
  const { state, retry, isSettled, favorites, inLibrary, neededFavorites } = useShell()
  const feed = state.status === 'ready' ? state.feed : null

  // The newest page, without the titles that got a place in the library.
  const latest = useMemo(() => {
    const visible = feed && withoutAnswered(feed, inLibrary)
    return visible?.hero ? { ...visible, hero: visible.hero, taste: feed!.taste, favorites } : undefined
  }, [feed, inLibrary, favorites])
  // The page on screen does not move under the visitor: an answered title stays until "Next pick".
  const [page, release] = useSteady(latest, isSettled)
  const [hasMovedOn, setHasMovedOn] = useState(false)
  const next = () => {
    setHasMovedOn(true)
    release()
  }

  // Its reasons are about these favorites, so without one of them the page is no longer true.
  const isOutdated = page?.favorites.some((film) => !favorites.includes(film)) ?? false
  useEffect(() => {
    if (isOutdated) release()
  }, [isOutdated, release])

  const personal = page?.shelves.find((s) => s.id === 'because_you_liked')
  const others = page?.shelves.filter((s) => s !== personal) ?? []
  const isAnswered = page !== undefined && inLibrary.has(page.hero.film.id)
  const hasOtherAnswers = page?.shelves.some((s) => s.items.some((r) => inLibrary.has(r.film.id))) || (page?.topPick && inLibrary.has(page.topPick.film.id))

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
      {!page && state.status === 'loading' && <ForYouSkeleton />}
      {!page && state.status === 'error' && <ServerError onRetry={retry} />}
      {!page && (state.status === 'empty' || state.status === 'ready') && <ForYouEmpty />}

      {page && (
        <main className="pb-32 md:pb-20">
          <Hero key={page.hero.film.id} rec={page.hero} onNext={isAnswered ? next : undefined} takesFocus={hasMovedOn} />

          <div className="relative flex flex-col gap-10 md:-mt-10 md:gap-14">
            {personal && (
              <PosterShelf
                title={personal.title}
                action={
                  hasOtherAnswers && !isAnswered ? (
                    <button type="button" onClick={next} className="h-11 text-[15px] font-semibold whitespace-nowrap hover:underline">Update my picks</button>
                  ) : (
                    <Link to="/explore" className="flex h-11 items-center text-[15px] whitespace-nowrap text-white/70 hover:text-white">
                      Explore all
                    </Link>
                  )
                }
                items={personal.items}
              />
            )}

            <section className="flex flex-col gap-4 px-5 md:px-14">
              <SectionHeader title="Why these titles" />
              <div className="flex flex-wrap gap-5">
                <div className="flex-[1_1_340px]">
                  <TasteCard taste={page.taste} picks={page.favorites} />
                </div>
                {page.topPick && (
                  <div className="flex-[1.4_1_440px]">
                    <TopPickCard rec={page.topPick} />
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
