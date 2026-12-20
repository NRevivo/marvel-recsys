import type { ReactNode } from 'react'

interface StateMessageProps {
  visual: ReactNode
  title: string
  body: string
  /** Buttons or links, stacked under the text. */
  actions?: ReactNode
  footnote?: string
  /** "alert" for errors, "status" for empty or no-results. */
  role?: 'alert' | 'status'
  headingLevel?: 'h1' | 'h2'
}

/** Centered message for error, empty and no-results states. */
export function StateMessage({ visual, title, body, actions, footnote, role = 'status', headingLevel = 'h1' }: StateMessageProps) {
  const Heading = headingLevel
  return (
    <div role={role} className="mx-auto flex max-w-[310px] flex-col items-center gap-2.5 text-center">
      <div className="mb-2.5">{visual}</div>
      <Heading className="m-0 text-2xl leading-tight font-bold tracking-[-0.02em]">{title}</Heading>
      <p className="m-0 text-[15px] leading-relaxed text-white/60">{body}</p>
      {actions && <div className="mt-[18px] flex flex-col items-center gap-1">{actions}</div>}
      {footnote && <p className="m-0 mt-3.5 text-[13px] leading-snug text-white/45">{footnote}</p>}
    </div>
  )
}
