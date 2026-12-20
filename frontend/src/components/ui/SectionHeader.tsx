import type { ReactNode } from 'react'

interface SectionHeaderProps {
  title: string
  subtitle?: string
  /** Right side, e.g. a "See all" link. */
  action?: ReactNode
  className?: string
}

export function SectionHeader({ title, subtitle, action, className = '' }: SectionHeaderProps) {
  return (
    <div className={`flex items-end justify-between gap-4 ${className}`}>
      <div className="flex flex-col gap-0.5">
        <h2 className="m-0 text-[22px] font-bold tracking-[-0.02em] md:text-[28px]">{title}</h2>
        {subtitle && <p className="m-0 text-[13px] text-white/55 md:text-[15px]">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}
