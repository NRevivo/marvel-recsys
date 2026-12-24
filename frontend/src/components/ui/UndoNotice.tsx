import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router'
import { useLibrary, type Notice } from '../../data/LibraryProvider'
import type { Film } from '../../types'
import { StarRating } from '../film/StarRating'
import { Icon } from './Icon'

const VISIBLE_MS = 8000
const button = 'h-11 shrink-0 rounded-full px-3.5 text-[15px] font-semibold hover:bg-white/12'

/**
 * The message after a library action, with Undo. It leaves by itself, but waits while the pointer or
 * the keyboard focus is on it, and while it asks for a rating that was not given yet.
 */
export function UndoNotice() {
  const { notice, closeNotice } = useLibrary()
  const { pathname } = useLocation()
  const [isHeld, setIsHeld] = useState(false)
  const waits = isHeld || notice?.isWaiting

  useEffect(() => {
    if (!notice || waits) return
    const timer = setTimeout(closeNotice, VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [notice, waits, closeNotice])

  // A message that closes under the pointer sends no "leave" event.
  useEffect(() => {
    if (!notice) setIsHeld(false)
  }, [notice])

  // A question about a title does not follow the visitor to another page.
  const isAsking = useRef(false)
  isAsking.current = Boolean(notice?.ask)
  useEffect(() => () => {
    if (isAsking.current) closeNotice()
  }, [pathname, closeNotice])

  return (
    <>
      <p role="status" className="sr-only">{notice?.text}</p>
      <div className="pointer-events-none fixed inset-x-4 bottom-[calc(max(22px,env(safe-area-inset-bottom))+76px)] z-40 flex justify-center md:bottom-8">
        {notice && (
          <div
            // The same card stays when its own stars or heart are used, so the focus stays too.
            key={notice.ask?.id ?? notice.id}
            onPointerEnter={() => setIsHeld(true)}
            onPointerLeave={() => setIsHeld(false)}
            onFocus={() => setIsHeld(true)}
            onBlur={() => setIsHeld(false)}
            className={`pointer-events-auto max-w-[620px] animate-[notice-in_0.25s_var(--ease-apple)] rounded-[26px] bg-[#2a2a2d] shadow-[0_18px_50px_rgb(0_0_0/0.7),inset_0_0_0_0.5px_rgb(255_255_255/0.22)] ${notice.ask ? 'w-full md:w-auto' : ''}`}
          >
            {notice.ask ? <Question notice={notice} film={notice.ask} /> : <Message notice={notice} />}
          </div>
        )}
      </div>
    </>
  )
}

function Message({ notice }: { notice: Notice }) {
  return (
    <div className="flex items-center gap-x-1 py-1 pr-1.5 pl-5">
      <span className="min-w-[150px] flex-1 py-2 pr-3 text-[15px] leading-snug">{notice.text}</span>
      <UndoButton notice={notice} />
    </div>
  )
}

/** "How was it?" after a title was marked as watched, or the stars of one title of the Watched list. */
function Question({ notice, film }: { notice: Notice; film: Film }) {
  const { markOf, starsOf, rate, change, closeNotice } = useLibrary()
  const card = useRef<HTMLDivElement>(null)
  const stars = starsOf(film.id)
  const isFavorite = markOf(film.id) === 'favorite'

  // Opened by a button: the focus comes here, and goes back when the card closes.
  const isRequested = !notice.undo
  useEffect(() => {
    if (!isRequested) return
    const opener = document.activeElement
    const element = card.current
    element?.querySelector('input')?.focus({ preventScroll: true })
    return () => {
      const hadFocus = !document.activeElement || document.activeElement === document.body || element?.contains(document.activeElement)
      if (hadFocus && opener instanceof HTMLElement && opener.isConnected) opener.focus({ preventScroll: true })
    }
    // Only when the card opens: after the first answer the same card has something to undo.
  }, [])

  return (
    <div
      ref={card}
      role="group"
      aria-label={`Rate ${film.title}`}
      onKeyDown={(event) => event.key === 'Escape' && closeNotice()}
      className="flex flex-col px-5 pt-3 pb-2 md:min-w-[420px]"
    >
      <div className="-mr-3.5 flex min-h-11 items-center justify-between gap-2">
        <span className="text-[15px] leading-snug text-white/75">{notice.text}</span>
        <UndoButton notice={notice} />
      </div>
      <p className="m-0 text-xl font-bold tracking-[-0.02em]">{stars ? 'Your rating' : 'How was it?'}</p>
      <StarRating title={film.title} value={stars} onRate={(next) => rate(film, next)} />
      <div className="-mx-3.5 flex items-center">
        <button
          type="button"
          aria-pressed={isFavorite}
          onClick={() => change(film, isFavorite ? 'removeFavorite' : 'addFavorite')}
          className={`${button} flex items-center gap-1.5`}
        >
          <Icon name="heart" size={19} filled={isFavorite} className={isFavorite ? 'text-accent' : ''} /> Favorite
        </button>
        {stars && <button type="button" className={`${button} text-white/75`} onClick={() => rate(film, null)}>Clear rating</button>}
        <button type="button" className={`${button} ml-auto`} onClick={closeNotice}>{stars ? 'Done' : 'Not now'}</button>
      </div>
    </div>
  )
}

function UndoButton({ notice: { undo } }: { notice: Notice }) {
  const { restore } = useLibrary()
  return undo && <button type="button" className={`${button} text-accent-soft`} onClick={() => restore(undo)}>Undo</button>
}
