import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type PointerEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { useLibrary } from '../../data/LibraryProvider'
import { togglesOf, TOGGLES } from '../../data/titleActions'
import type { Film } from '../../types'
import { StarRating } from '../film/StarRating'
import { Icon } from '../ui/Icon'
import { Poster } from '../ui/Poster'
import { RatingNote } from './Rating'

interface QuickPanelValue {
  /** `from`: the button that opens it. On a wide screen the panel sits next to it. */
  open: (film: Film, from: HTMLElement) => void
  isOpen: boolean
}

const QuickPanelContext = createContext<QuickPanelValue | null>(null)

export function useQuickPanel() {
  const context = useContext(QuickPanelContext)
  if (!context) throw new Error('useQuickPanel needs a QuickPanelProvider above it')
  return context
}

/** One panel for the whole app. It lives above the screens, so it stays when a card leaves its list. */
export function QuickPanelProvider({ children }: { children: ReactNode }) {
  const [shown, setShown] = useState<{ film: Film; place: DOMRect } | null>(null)
  const { pathname } = useLocation()
  const close = useCallback(() => setShown(null), [])
  useEffect(close, [pathname, close])

  const isOpen = shown !== null
  const value = useMemo(() => ({ isOpen, open: (film: Film, from: HTMLElement) => setShown({ film, place: from.getBoundingClientRect() }) }), [isOpen])
  return (
    <QuickPanelContext value={value}>
      {children}
      {shown && <QuickPanel key={shown.film.id} film={shown.film} place={shown.place} onClose={close} />}
    </QuickPanelContext>
  )
}

const GAP = 8
const EDGE = 16

/**
 * Stars, the four switches and the title's page. A native dialog: the browser keeps the focus inside,
 * closes it with Escape and gives the focus back. A sheet at the bottom on a phone.
 */
function QuickPanel({ film, place, onClose }: { film: Film; place: DOMRect; onClose: () => void }) {
  const { markOf, starsOf, rate, change, notice, restore } = useLibrary()
  const dialog = useRef<HTMLDialogElement>(null)
  const startedOutside = useRef(false)
  const mark = markOf(film.id)
  const stars = starsOf(film.id)
  const undo = notice?.undo && film.id in notice.undo ? notice.undo : undefined

  useLayoutEffect(() => {
    const element = dialog.current!
    const opener = document.activeElement
    element.showModal()
    if (window.matchMedia('(min-width: 768px)').matches) {
      const { width, height } = element.getBoundingClientRect()
      const below = place.bottom + GAP
      const top = below + height + EDGE <= window.innerHeight ? below : place.top - GAP - height
      element.style.left = `${clamp(place.right - width, EDGE, window.innerWidth - width - EDGE)}px`
      element.style.top = `${clamp(top, EDGE, window.innerHeight - height - EDGE)}px`
    }
    window.addEventListener('resize', onClose)
    return () => {
      window.removeEventListener('resize', onClose)
      element.close()
      // The card may have left its list. The page keeps the focus then, not the top of the document.
      const target = opener instanceof HTMLElement && opener.isConnected ? opener : document.getElementById('content')
      target?.focus({ preventScroll: true })
    }
  }, [place, onClose])

  const isOutside = (event: PointerEvent | React.MouseEvent) => event.target === dialog.current
  return (
    <dialog
      ref={dialog}
      aria-labelledby="quick-panel-title"
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      // Closes on a press that starts and ends outside, so sliding over the stars never closes it.
      onPointerDown={(event) => { startedOutside.current = isOutside(event) }}
      onClick={(event) => { if (startedOutside.current && isOutside(event)) onClose() }}
      className="fixed inset-x-0 top-auto bottom-0 m-0 max-h-[92dvh] w-full max-w-none animate-[sheet-in_0.28s_var(--ease-apple)] overflow-y-auto overscroll-contain rounded-t-[26px] bg-panel p-0 text-white shadow-[0_24px_70px_rgb(0_0_0/0.8),inset_0_0_0_0.5px_rgb(255_255_255/0.2)] outline-none backdrop:bg-black/60 md:inset-auto md:w-[340px] md:animate-[notice-in_0.18s_var(--ease-apple)] md:rounded-[22px] md:backdrop:bg-black/25"
    >
      {/* autoFocus: the panel itself takes the focus, so arrow keys do not start changing the stars. */}
      <div tabIndex={-1} autoFocus className="px-5 pt-4 pb-[max(14px,env(safe-area-inset-bottom))] outline-none md:pb-3">
        <div className="flex items-center gap-3">
          <Poster film={film} showTitle={false} className="h-[60px] w-10 shrink-0 rounded-md!" />
          <div className="min-w-0 flex-1">
            <h2 id="quick-panel-title" className="m-0 line-clamp-2 text-[17px] leading-tight font-semibold">{film.title}</h2>
            <p className="m-0 mt-0.5 text-[13px] text-white/65">{[film.year, film.runtime].filter(Boolean).join(' · ')}</p>
          </div>
          <button type="button" aria-label="Close" onClick={onClose} className="-mr-2.5 flex size-11 shrink-0 items-center justify-center self-start rounded-full text-white/70 hover:bg-white/10 hover:text-white">
            <Icon name="close" size={18} />
          </button>
        </div>

        <div className="mt-1.5 flex items-center justify-between">
          <StarRating title={film.title} value={stars} onRate={(next) => rate(film, next)} />
          {stars && (
            <button type="button" onClick={() => rate(film, null)} className="-mr-2 h-11 rounded-full px-2 text-[13px] text-white/70 hover:text-white">
              Clear<span className="sr-only"> rating</span>
            </button>
          )}
        </div>
        <RatingNote film={film} />

        <ul className="m-0 mt-3 list-none p-0">
          {togglesOf(mark).map(({ name, isOn, action, label, isAvailable }) => (
            <li key={name} className="border-t border-white/10">
              <button
                type="button"
                aria-pressed={isOn}
                disabled={!isAvailable}
                title={isAvailable ? label : undefined}
                onClick={() => change(film, action)}
                className="-mx-2 flex h-12 w-[calc(100%+16px)] items-center gap-3 rounded-lg px-2 text-left text-[15px] font-medium enabled:hover:bg-white/8 disabled:text-white/35 md:h-11"
              >
                <Icon name={TOGGLES[name].icon} size={20} filled={isOn && (name === 'favorite' || name === 'watchlist')} className={isOn && name === 'favorite' ? 'text-accent' : ''} />
                <span className="flex-1">{TOGGLES[name].state}</span>
                <Switch isOn={isOn} />
              </button>
            </li>
          ))}
          <li className="border-t border-white/10">
            <Link to={`/title/${film.id}`} onClick={onClose} className="-mx-2 flex h-12 items-center gap-3 rounded-lg px-2 text-[15px] font-medium hover:bg-white/8 md:h-11">
              <Icon name="info" size={20} />
              <span className="flex-1">Details</span>
              <Icon name="chevron" size={16} className="text-white/55" />
            </Link>
          </li>
        </ul>

        {/* Behind the panel the page's own message cannot be reached, so it is shown here. */}
        <div role="status" className={`flex min-h-11 items-center justify-between gap-2 border-t text-[13px] leading-snug text-white/70 ${undo ? 'border-white/10' : 'border-transparent'}`}>
          {undo && notice!.text}
          {undo && (
            <button
              type="button"
              onClick={(event) => {
                event.currentTarget.closest('dialog')?.querySelector<HTMLElement>('[tabindex="-1"]')?.focus()
                restore(undo)
              }}
              className="-mr-2 h-11 shrink-0 rounded-full px-3 text-[15px] font-semibold text-white hover:bg-white/10"
            >
              Undo
            </button>
          )}
        </div>
      </div>
    </dialog>
  )
}

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value))

function Switch({ isOn }: { isOn: boolean }) {
  return (
    <span aria-hidden="true" className={`flex size-6 items-center justify-center rounded-full ${isOn ? 'bg-ivory text-ink' : 'shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.28)]'}`}>
      {isOn && <Icon name="check" size={14} strokeWidth={3} />}
    </span>
  )
}
