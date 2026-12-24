import { useCallback, useEffect, useRef, useState, type PointerEvent } from 'react'
import { starsAt, type Stars } from '../../data/library'

/** Arrow keys pass through many values. The one you stop on is saved, as one change with one Undo. */
const KEYBOARD_PAUSE_MS = 700

type Size = 'lg' | 'md' | 'sm'
const SIZE: Record<Size, { star: string; row: string; number: string }> = {
  lg: { star: 'h-14 w-[42px] px-1', row: '-ml-1 gap-3', number: 'text-[26px]' },
  md: { star: 'h-11 w-[37px] px-1 md:w-10', row: 'gap-2', number: 'text-[19px]' },
  sm: { star: 'h-9 w-[22px] px-px', row: '-ml-0.5', number: '' },
}

interface StarRatingProps {
  title: string
  value: Stars | undefined
  /** null: the rating is removed. */
  onRate: (stars: Stars | null) => void
  /** lg and md: with the number, for fingers. sm: under a poster, for a mouse. */
  size?: Size
}

/**
 * Five stars in half steps. A tap or a click chooses; sliding along the row previews and chooses
 * where it ends. For the keyboard and screen readers it is a real slider, hidden under the stars.
 */
export function StarRating({ title, value, onRate, size = 'lg' }: StarRatingProps) {
  /** What the pointer or the keyboard is on, before it is saved. 0: no rating. */
  const [draft, setDraft] = useState<Stars | 0 | null>(null)
  /** Counts saved ratings: each one plays the small animation again. */
  const [saves, setSaves] = useState(0)
  const shown = draft ?? value ?? 0

  const save = useCallback((stars: Stars | 0) => {
    setDraft(null)
    if (stars === (value ?? 0)) return
    if (stars) setSaves((n) => n + 1)
    onRate(stars || null)
  }, [value, onRate])

  const keyboard = useDelayed(save, KEYBOARD_PAUSE_MS)

  const at = (event: PointerEvent) => {
    const row = event.currentTarget.getBoundingClientRect()
    return starsAt((event.clientX - row.left) / row.width)
  }

  return (
    // The first star, not its touch area, lines up with the text around it.
    <div className={`flex items-center ${SIZE[size].row}`}>
      <div
        // pan-y: the page still scrolls when the finger moves up or down.
        className="relative cursor-pointer touch-pan-y rounded-lg select-none has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-white"
        onPointerDown={(event) => {
          if (event.button !== 0) return
          keyboard.cancel()
          event.currentTarget.setPointerCapture(event.pointerId)
          setDraft(at(event))
        }}
        onPointerMove={(event) => setDraft(at(event))}
        onPointerUp={(event) => event.button === 0 && save(at(event))}
        onPointerLeave={() => setDraft(null)}
        onPointerCancel={() => setDraft(null)}
      >
        <input
          type="range"
          min={0}
          max={5}
          step={0.5}
          value={shown}
          aria-label={`Your rating for ${title}`}
          aria-valuetext={shown ? `${shown} out of 5 stars` : 'Not rated'}
          onChange={(event) => {
            const stars = Number(event.target.value) as Stars | 0
            setDraft(stars)
            keyboard.start(stars)
          }}
          onKeyDown={(event) => {
            if (event.key === 'Enter') keyboard.flush()
            if (event.key === 'Escape') {
              keyboard.cancel()
              setDraft(null)
            }
          }}
          onBlur={keyboard.flush}
          className="pointer-events-none absolute inset-0 m-0 size-full opacity-0"
        />
        <StarRow size={size} className="text-white/38" />
        <div
          aria-hidden="true"
          className="absolute inset-0 transition-[clip-path] duration-200 ease-apple"
          style={{ clipPath: `inset(0 ${100 - shown * 20}% 0 0)` }}
        >
          <StarRow key={saves} size={size} isPopping={saves > 0} className="text-star" />
        </div>
      </div>
      {size !== 'sm' && (size === 'lg' || shown > 0) && (
        <span aria-hidden="true" className={`min-w-[2ch] ${SIZE[size].number} leading-none font-bold tracking-[-0.03em] tabular-nums ${shown ? 'text-white' : 'text-white/35'}`}>
          {shown ? shown.toFixed(1) : '–'}
        </span>
      )}
    </div>
  )
}

export function StarShape({ className }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" className={className} fill="currentColor" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round">
      <path d="M12 3.2l2.7 5.55 6.1.85-4.45 4.25 1.1 6.05L12 17l-5.45 2.9 1.1-6.05L3.2 9.6l6.1-.85z" />
    </svg>
  )
}

function StarRow({ size, isPopping = false, className }: { size: Size; isPopping?: boolean; className: string }) {
  return (
    <div className={`flex ${className}`}>
      {[0, 1, 2, 3, 4].map((i) => (
        <span
          key={i}
          className={`${SIZE[size].star} flex shrink-0 items-center ${isPopping ? 'animate-[star-pop_0.32s_var(--ease-apple)_both]' : ''}`}
          style={isPopping ? { animationDelay: `${i * 28}ms` } : undefined}
        >
          <StarShape className="w-full" />
        </span>
      ))}
    </div>
  )
}

/** Calls `action` with the last value after a pause, or at once when flushed or taken off the page. */
function useDelayed<T>(action: (value: T) => void, ms: number) {
  const latest = useRef(action)
  useEffect(() => {
    latest.current = action
  }, [action])
  const [delayed] = useState(() => {
    let waiting: { value: T; timer: ReturnType<typeof setTimeout> } | null = null
    const cancel = () => {
      if (waiting) clearTimeout(waiting.timer)
      waiting = null
    }
    const flush = () => {
      if (!waiting) return
      const { value } = waiting
      cancel()
      latest.current(value)
    }
    return {
      cancel,
      flush,
      start: (value: T) => {
        cancel()
        waiting = { value, timer: setTimeout(flush, ms) }
      },
    }
  })
  useEffect(() => delayed.flush, [delayed])
  return delayed
}
