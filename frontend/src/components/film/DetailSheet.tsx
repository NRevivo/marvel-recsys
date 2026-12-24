import type { Film, FilmItem, Taste } from '../../types'
import { GlassButton } from '../ui/GlassButton'
import { Icon } from '../ui/Icon'
import { Poster } from '../ui/Poster'
import { Sheet, SheetGrabber } from '../ui/Sheet'
import { ToneMeter } from '../ui/ToneMeter'
import { FilmActions } from './FilmActions'
import { HeroArt } from './HeroArt'

interface DetailSheetProps {
  item: FilmItem | null
  /** Shown on the tone meter next to the film. Missing before the first feed loads. */
  taste?: Taste
  /** Other titles from the visitor's page; not chosen by likeness to this film. */
  moreForYou: Film[]
  isLiked: (film: Film) => boolean
  onClose: () => void
  onLike: (film: Film) => void
  onDismiss: (film: Film) => void
  onOpen: (film: Film) => void
}

/** Film details: artwork, actions, why it was recommended, about, more for you. */
export function DetailSheet({ item, taste, moreForYou, isLiked, onClose, onLike, onDismiss, onOpen }: DetailSheetProps) {
  const film = item?.film
  const others = moreForYou.filter((f) => f.id !== film?.id)

  return (
    <Sheet open={!!film} onClose={onClose} label={film?.title ?? 'Film details'}>
      {item && film && (
        <div className="pb-10">
          <div className="relative h-[320px]">
            <HeroArt film={film} layout="centered" />
            <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-[200px] bg-[linear-gradient(to_bottom,transparent,var(--color-sheet))]" />
            <SheetGrabber />
            <GlassButton icon="close" aria-label="Close" size="sm" className="absolute! top-[18px] right-[18px] size-11!" onClick={onClose} />
          </div>

          <div className="relative -mt-[106px] flex flex-col gap-1.5 px-5">
            <h2 className="m-0 text-4xl leading-[1.05] font-bold tracking-[-0.03em]">{film.title}</h2>
            <p className="m-0 text-sm text-white/60">{film.year} · {film.runtime} · {film.genres.join(', ')}</p>
            <div className="mt-3.5">
              {isLiked(film) ? (
                <p className="m-0 flex h-[50px] items-center justify-center gap-2 rounded-full bg-white/10 text-base font-semibold">
                  <Icon name="check" size={18} strokeWidth={2.6} className="text-accent-soft" /> In your picks
                </p>
              ) : (
                <FilmActions title={film.title} layout="wide" onLike={() => onLike(film)} onDismiss={() => onDismiss(film)} />
              )}
            </div>
          </div>

          {(item.reason || taste) && (
            <section className="mt-8 flex flex-col gap-2.5 px-5">
              <h3 className="m-0 text-xl font-bold tracking-[-0.015em]">{item.reason ? "Why it's here" : 'How it fits your taste'}</h3>
              <div className="flex flex-col gap-4 rounded-[20px] bg-surface p-4">
                {item.reason && <p className="m-0 text-[15px] leading-normal text-white/85">{item.explanation ?? item.reason}</p>}
                <ToneMeter
                  showLegend
                  markers={[
                    ...(taste ? [{ value: taste.tone, label: 'You' }] : []),
                    { value: film.tone, label: 'This film', color: 'var(--color-accent)' },
                  ]}
                />
              </div>
            </section>
          )}

          {film.blurb && (
            <section className="mt-8 flex flex-col gap-2 px-5">
              <h3 className="m-0 text-xl font-bold tracking-[-0.015em]">About</h3>
              <p className="m-0 text-[15px] leading-relaxed text-white/70">{film.blurb}</p>
            </section>
          )}

          {others.length > 0 && (
            <section className="mt-8 flex flex-col gap-3">
              <h3 className="m-0 px-5 text-xl font-bold tracking-[-0.015em]">More for you</h3>
              <ul className="no-scrollbar m-0 flex list-none gap-3 overflow-x-auto p-0 px-5">
                {others.map((f) => (
                  <li key={f.id} className="shrink-0">
                    <button type="button" aria-label={f.title} onClick={() => onOpen(f)}>
                      <Poster film={f} className="h-[177px] w-[118px]" />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </Sheet>
  )
}
