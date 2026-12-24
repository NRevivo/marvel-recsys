import { useEffect, useState } from 'react'
import { useLibrary } from '../../data/LibraryProvider'

const VISIBLE_MS = 8000

/** The message after a library action. It waits while the pointer or the keyboard focus is on it. */
export function UndoNotice() {
  const { notice, restore, change, closeNotice } = useLibrary()
  const [isHeld, setIsHeld] = useState(false)

  useEffect(() => {
    if (!notice || isHeld) return
    const timer = setTimeout(closeNotice, VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [notice, isHeld, closeNotice])

  // A message that closes under the pointer sends no "leave" event.
  useEffect(() => {
    if (!notice) setIsHeld(false)
  }, [notice])

  const button = 'h-11 shrink-0 rounded-full px-3.5 text-[15px] font-semibold hover:bg-white/12'
  return (
    <div role="status" className="pointer-events-none fixed inset-x-4 bottom-[calc(max(22px,env(safe-area-inset-bottom))+76px)] z-40 flex justify-center md:bottom-8">
      {notice && (
        <div
          key={notice.id}
          onPointerEnter={() => setIsHeld(true)}
          onPointerLeave={() => setIsHeld(false)}
          onFocus={() => setIsHeld(true)}
          onBlur={() => setIsHeld(false)}
          className="pointer-events-auto flex max-w-[620px] animate-[notice-in_0.25s_var(--ease-apple)] flex-wrap items-center justify-end gap-x-1 rounded-[26px] bg-[#2a2a2d] py-1 pr-1.5 pl-5 shadow-[0_18px_50px_rgb(0_0_0/0.7),inset_0_0_0_0.5px_rgb(255_255_255/0.22)]"
        >
          <span className="min-w-[150px] flex-1 py-2 pr-3 text-[15px] leading-snug">{notice.text}</span>
          {notice.canLove && (
            <button type="button" className={button} onClick={() => change(notice.canLove!, 'addFavorite')}>I loved it</button>
          )}
          <button type="button" className={`${button} text-accent-soft`} onClick={() => restore(notice.undo)}>Undo</button>
        </div>
      )}
    </div>
  )
}
