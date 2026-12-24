import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

type Variant = 'primary' | 'glass' | 'quiet' | 'state'
type Size = 'sm' | 'md' | 'lg' | 'bar'

const variantClass: Record<Variant, string> = {
  primary: 'bg-ivory text-ink hover:bg-white',
  glass: 'glass text-white hover:bg-white/18',
  quiet: 'bg-white/12 text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.22)] hover:bg-white/18',
  /** Something that is on. */
  state: 'text-white shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.4)] hover:bg-white/10',
}

const sizeClass: Record<Size, { pill: string; circle: string; icon: number }> = {
  sm: { pill: 'h-11 px-[18px] text-sm', circle: 'size-10', icon: 16 },
  md: { pill: 'h-[50px] px-[30px] text-base', circle: 'size-[50px]', icon: 18 },
  lg: { pill: 'h-14 px-8 text-[17px]', circle: 'size-14', icon: 20 },
  /** Side by side in TitleBar: two fit on a phone. */
  bar: { pill: 'h-12 px-2 text-sm whitespace-nowrap max-md:gap-1.5 md:px-5 md:text-[15px]', circle: 'size-12', icon: 18 },
}

const base =
  'inline-flex shrink-0 items-center justify-center gap-2 rounded-full font-semibold transition-colors duration-200 disabled:bg-white/10 disabled:text-white/45 disabled:shadow-none'

export function glassButtonClass(variant: Variant = 'glass', size: Size = 'md', iconOnly = false) {
  const s = sizeClass[size]
  return [base, variantClass[variant], iconOnly ? s.circle : s.pill].join(' ')
}

interface GlassButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
  icon?: IconName
  iconFilled?: boolean
  trailingIcon?: IconName
  children?: ReactNode
}

/**
 * The one button of the app. Pill with text, or a circle when it has only an icon
 * (then `aria-label` is required by convention).
 */
export function GlassButton({ variant = 'glass', size = 'md', icon, iconFilled, trailingIcon, children, className = '', ...rest }: GlassButtonProps) {
  const iconOnly = !children
  return (
    <button type="button" className={`${glassButtonClass(variant, size, iconOnly)} ${className}`} {...rest}>
      {icon && <Icon name={icon} size={sizeClass[size].icon} strokeWidth={iconOnly ? 2 : 2.4} filled={iconFilled} />}
      {children}
      {trailingIcon && <Icon name={trailingIcon} size={sizeClass[size].icon} strokeWidth={2.4} />}
    </button>
  )
}
