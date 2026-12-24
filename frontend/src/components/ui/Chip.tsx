import type { ButtonHTMLAttributes } from 'react'

interface ChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** Filter chips show a selected state; suggestion chips leave this undefined. */
  selected?: boolean
}

/** Small capsule for filters and search suggestions. Selected: white with black text. */
export function Chip({ selected, className = '', children, ...rest }: ChipProps) {
  const look = selected ? 'bg-white text-black font-semibold' : 'bg-white/8 text-white/85 font-medium hover:bg-white/14'
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={`h-11 shrink-0 rounded-full px-4 whitespace-nowrap text-[15px] transition-colors duration-200 ${look} ${className}`}
      {...rest}
    >
      {children}
    </button>
  )
}
