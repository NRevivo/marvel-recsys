import { useEffect, useRef, type ReactNode } from 'react'

interface SheetProps {
  open: boolean
  onClose: () => void
  label: string
  children: ReactNode
  /** Width of the centered panel on desktop. */
  desktopWidth?: 'md' | 'sm'
}

/**
 * Base for every sheet: a bottom sheet on mobile, a centered panel on desktop.
 * Built on <dialog>, so focus trapping and Escape come from the browser.
 */
export function Sheet({ open, onClose, label, children, desktopWidth = 'md' }: SheetProps) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  const width = desktopWidth === 'md' ? 'md:w-[560px] md:h-[min(860px,calc(100dvh-80px))]' : 'md:w-[460px] md:h-auto md:max-h-[calc(100dvh-80px)]'

  return (
    <dialog
      ref={ref}
      aria-label={label}
      onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && onClose()}
      className={`m-0 mt-auto h-[calc(100dvh-34px)] max-h-none w-full max-w-none overflow-hidden rounded-t-[34px] bg-sheet p-0 text-white backdrop:bg-black/60 open:animate-[sheet-in_0.35s_var(--ease-apple)] backdrop:animate-[fade-in_0.3s] md:m-auto md:rounded-[34px] ${width}`}
    >
      {open && <div className="no-scrollbar relative h-full overflow-y-auto">{children}</div>}
    </dialog>
  )
}

/** The handle shown at the top of a sheet on mobile. */
export function SheetGrabber() {
  return <span aria-hidden="true" className="absolute top-2 left-1/2 z-10 h-[5px] w-9 -translate-x-1/2 rounded-full bg-white/35 md:hidden" />
}
