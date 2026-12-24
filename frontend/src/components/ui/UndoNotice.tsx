import { useEffect, useState } from 'react'
import { useLibrary } from '../../data/LibraryProvider'
import { useQuickPanel } from '../title/QuickPanel'

const VISIBLE_MS = 8000
const button = 'h-11 shrink-0 rounded-full px-3.5 text-[15px] font-semibold text-white hover:bg-white/12'

/**
 * The message after a library action, with Undo. It leaves by itself, but waits while the pointer or
 * the keyboard focus is on it, and behind the quick panel, which shows the same message.
 */
export function UndoNotice() {
  const { notice, closeNotice, restore } = useLibrary()
  const panel = useQuickPanel()
  const [isHeld, setIsHeld] = useState(false)
  const waits = isHeld || panel.isOpen

  useEffect(() => {
    if (!notice || waits) return
    const timer = setTimeout(closeNotice, VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [notice, waits, closeNotice])

  // A message that closes under the pointer sends no "leave" event.
  useEffect(() => {
    if (!notice) setIsHeld(false)
  }, [notice])

  return (
    <>
      <p role="status" className="sr-only">{notice?.text}</p>
      <div className="pointer-events-none fixed inset-x-4 bottom-[calc(max(22px,env(safe-area-inset-bottom))+76px)] z-40 flex justify-center md:bottom-8">
        {notice && !panel.isOpen && (
          <div
            key={notice.id}
            onPointerEnter={() => setIsHeld(true)}
            onPointerLeave={() => setIsHeld(false)}
            onFocus={() => setIsHeld(true)}
            onBlur={() => setIsHeld(false)}
            className="pointer-events-auto flex max-w-[620px] animate-[notice-in_0.25s_var(--ease-apple)] items-center gap-x-1 rounded-[26px] bg-panel py-1 pr-1.5 pl-5 shadow-[0_18px_50px_rgb(0_0_0/0.7),inset_0_0_0_0.5px_rgb(255_255_255/0.22)]"
          >
            <span className="min-w-[120px] flex-1 py-2 pr-2 text-[15px] leading-snug">{notice.text}</span>
            {notice.rate && (
              <button type="button" className={button} onClick={(event) => panel.open(notice.rate!, event.currentTarget)}>Rate it</button>
            )}
            <button type="button" className={button} onClick={() => restore(notice.undo)}>Undo</button>
          </div>
        )}
      </div>
    </>
  )
}
