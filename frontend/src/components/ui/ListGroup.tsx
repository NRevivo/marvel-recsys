import type { ReactNode } from 'react'
import { Icon } from './Icon'

interface ListGroupProps {
  title?: string
  footer?: string
  children: ReactNode
}

/** Rounded group of rows with an optional caption above and note below, like iOS Settings. */
export function ListGroup({ title, footer, children }: ListGroupProps) {
  return (
    <section className="flex flex-col gap-2">
      {title && <h3 className="m-0 px-4 text-[13px] font-normal tracking-wide text-white/50 uppercase">{title}</h3>}
      <ul className="m-0 list-none overflow-hidden rounded-[14px] bg-surface p-0">{children}</ul>
      {footer && <p className="m-0 px-4 text-[13px] leading-snug text-white/45">{footer}</p>}
    </section>
  )
}

interface ListRowProps {
  label: string
  /** Value on the right, e.g. a count. */
  value?: string
  onClick?: () => void
  /** nav: opens something (chevron). action: centered button. destructive: centered, red. */
  kind?: 'nav' | 'action' | 'destructive'
  disabled?: boolean
}

/** One row of a ListGroup. Plain info when it has no onClick. */
export function ListRow({ label, value, onClick, kind = 'nav', disabled }: ListRowProps) {
  const centered = kind !== 'nav'
  const content = (
    <>
      <span className={`flex-1 ${centered ? 'text-center' : ''} ${kind === 'destructive' ? 'text-accent-soft' : ''}`}>{label}</span>
      {value && <span className="text-white/50">{value}</span>}
      {onClick && kind === 'nav' && <Icon name="chevron" size={14} strokeWidth={2.6} className="text-white/30" />}
    </>
  )
  const rowClass = 'flex min-h-11 w-full items-center gap-2 px-4 py-3 text-left text-[17px]'

  return (
    <li className="border-white/8 [&+li]:border-t">
      {onClick ? (
        <button type="button" onClick={onClick} disabled={disabled} className={`${rowClass} hover:bg-white/5 disabled:opacity-40 disabled:hover:bg-transparent`}>
          {content}
        </button>
      ) : (
        <div className={rowClass}>{content}</div>
      )}
    </li>
  )
}
