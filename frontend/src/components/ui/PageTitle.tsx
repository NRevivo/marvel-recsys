import type { ReactNode } from 'react'

interface PageTitleProps {
  title: string
  subtitle?: string
  action?: ReactNode
}

/** Large left-aligned page title (Explore, Profile). Collapses into MobileHeader on scroll. */
export function PageTitle({ title, subtitle, action }: PageTitleProps) {
  return (
    <div className="flex items-end justify-between gap-4">
      <div className="flex flex-col gap-1">
        <h1 className="m-0 text-[28px] leading-tight font-bold tracking-[-0.025em] md:text-[32px]">{title}</h1>
        {subtitle && <p className="m-0 text-[15px] text-white/60 md:text-[17px]">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}
