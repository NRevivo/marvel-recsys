import type { ReactNode } from 'react'
import { FilmGrid } from '../../components/film/FilmGrid'
import { MobileHeader } from '../../components/layout/MobileHeader'
import { GlassButton } from '../../components/ui/GlassButton'
import { Icon } from '../../components/ui/Icon'
import { PageTitle } from '../../components/ui/PageTitle'
import { SectionHeader } from '../../components/ui/SectionHeader'
import { StateMessage } from '../../components/ui/StateMessage'
import type { Film } from '../../types'

interface MyPicksScreenProps {
  /** Films the user said "I'm in" to, newest first. */
  liked: Film[]
  /** The films chosen in onboarding. */
  picks: Film[]
  onOpen: (film: Film) => void
  onEditPicks: () => void
  onGoToForYou: () => void
  onProfile: () => void
}

export function MyPicksScreen({ liked, picks, onOpen, onEditPicks, onGoToForYou, onProfile }: MyPicksScreenProps) {
  return (
    <>
      <MobileHeader title="My picks" variant="page" onProfile={onProfile} />
      <main className="mx-auto flex max-w-[1440px] flex-col gap-10 px-5 pt-[76px] pb-32 md:px-14 md:pt-32 md:pb-20">
        <PageTitle title="My picks" subtitle="What you're in for, and what we started from." />

        <Section
          title="You're in"
          subtitle={liked.length ? `${liked.length} ${liked.length === 1 ? 'film' : 'films'} to watch` : undefined}
        >
          {liked.length > 0 ? (
            <FilmGrid films={liked} onOpen={onOpen} />
          ) : (
            <div className="rounded-(--radius-card) bg-surface px-6 py-10">
              <StateMessage
                headingLevel="h2"
                visual={
                  <span className="flex size-14 items-center justify-center rounded-full bg-white/8 text-white/70">
                    <Icon name="heart" size={26} strokeWidth={1.8} />
                  </span>
                }
                title="Nothing here yet"
                body="Tap I'm in on a film and it lands here."
                actions={<GlassButton variant="primary" size="sm" onClick={onGoToForYou}>Go to For you</GlassButton>}
              />
            </div>
          )}
        </Section>

        <Section
          title="Started from"
          subtitle="The films you picked at the start. Changing them changes your recommendations."
          action={
            <button type="button" onClick={onEditPicks} className="h-11 shrink-0 px-1 text-[15px] text-white/65 hover:text-white">
              Edit
            </button>
          }
        >
          <FilmGrid films={picks} onOpen={onOpen} density="dense" />
        </Section>
      </main>
    </>
  )
}

function Section({ title, subtitle, action, children }: { title: string; subtitle?: string; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-4">
      <SectionHeader title={title} subtitle={subtitle} action={action} />
      {children}
    </section>
  )
}
