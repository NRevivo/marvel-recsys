import type { ReactNode } from 'react'
import { useParams } from 'react-router'
import { CharacterShelf } from '../../components/film/CharacterShelf'
import { HeroArt } from '../../components/film/HeroArt'
import { PosterShelf } from '../../components/film/PosterShelf'
import { TitleBar } from '../../components/title/TitleBar'
import { BackButton } from '../../components/layout/BackButton'
import { useCatalog } from '../../data/CatalogProvider'
import { usePageTitle } from '../../hooks/usePageTitle'
import { useTitleDetails } from '../../hooks/useTitleDetails'
import type { Film } from '../../types'
import { NotFound } from '../NotFound'
import { useShell } from '../Shell'

export function TitleScreen() {
  const { id = '' } = useParams()
  const film = useCatalog().byId.get(id)
  return film ? <TitlePage key={film.id} film={film} /> : <NotFound what="title" />
}

/** One title: its picture, its place in your library, and why it is recommended when it is, who is in it and what is close to it. */
function TitlePage({ film }: { film: Film }) {
  usePageTitle(film.title)
  const { state } = useShell()
  const { byId } = useCatalog()
  const details = useTitleDetails(film.id)
  const recommendation = state.status === 'ready' ? state.seen.get(film.id) : undefined
  const related = (details?.related.titleIds ?? []).flatMap((id) => byId.get(id) ?? []).map((film) => ({ film }))

  return (
    <main className="pb-16 md:pb-24">
      <section className="relative flex min-h-[600px] flex-col justify-end md:min-h-[min(780px,92dvh)]">
        <div className="absolute inset-x-0 top-0 h-[440px] md:h-full">
          <HeroArt film={film} />
          <div aria-hidden="true" className="absolute inset-0 hidden bg-[linear-gradient(90deg,rgb(0_0_0/0.86),rgb(0_0_0/0.4)_45%,transparent_72%)] md:block" />
          <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[75%] bg-[linear-gradient(to_bottom,transparent,rgb(0_0_0/0.6)_55%,#000)] md:h-[45%]" />
        </div>
        <BackButton fallback="/explore" className="absolute! top-4 left-5 z-10 md:top-[104px] md:left-14" />

        <div className="relative flex flex-col items-start gap-3 px-5 md:max-w-[680px] md:gap-4 md:px-14 md:pb-10">
          <h1 className="m-0 text-[44px] leading-[0.98] font-bold tracking-[-0.035em] text-balance md:text-[clamp(48px,6vw,80px)]">{film.title}</h1>
          <p className="m-0 text-[15px] text-white/75 md:text-[17px]">
            {[film.year, film.runtime, film.genres.join(', ')].filter(Boolean).join(' · ')}
          </p>
          <div className="mt-2 w-full"><TitleBar film={film} /></div>
        </div>
      </section>

      <div className="mt-8 grid gap-x-16 gap-y-9 px-5 md:mt-4 md:grid-cols-2 md:px-14">
        {recommendation && <TextBlock title="Why we recommend it">{recommendation.explanation}</TextBlock>}
        {film.blurb && <TextBlock title="The story">{film.blurb}</TextBlock>}
      </div>

      {details && details.cast.length > 0 && (
        <div className="mt-12 md:mt-16"><CharacterShelf cast={details.cast} /></div>
      )}
      {details && related.length > 0 && (
        <div className="mt-12 md:mt-16">
          <PosterShelf title={details.related.basis === 'characters' ? 'Related titles' : 'Similar in style'} items={related} />
        </div>
      )}
    </main>
  )
}

function TextBlock({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="m-0 text-[22px] font-bold tracking-[-0.02em] md:text-[28px]">{title}</h2>
      <p className="m-0 max-w-[60ch] text-[17px] leading-relaxed text-white/80">{children}</p>
    </section>
  )
}
