import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Icon, type IconName } from './Icon'

type Variant = 'primary' | 'glass' | 'quiet'
type Size = 'sm' | 'md' | 'lg'

const variantClass: Record<Variant, string> = {
  primary: 'glass-tint text-white',
  glass: 'glass text-white hover:bg-white/18',
  quiet: 'bg-white/12 text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.22)] hover:bg-white/18',
}

const sizeClass: Record<Size, { pill: string; circle: string; icon: number }> = {
  sm: { pill: 'h-10 px-[18px] text-sm', circle: 'size-10', icon: 16 },
  md: { pill: 'h-[50px] px-[30px] text-base', circle: 'size-[50px]', icon: 18 },
  lg: { pill: 'h-14 px-8 text-[17px]', circle: 'size-14', icon: 20 },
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
  children?: ReactNode
}

/**
 * The one button of the app. Pill with text, or a circle when it has only an icon
 * (then `aria-label` is required by convention).
 */
export function GlassButton({ variant = 'glass', size = 'md', icon, children, className = '', ...rest }: GlassButtonProps) {
  const iconOnly = !children
  return (
    <button type="button" className={`${glassButtonClass(variant, size, iconOnly)} ${className}`} {...rest}>
      {icon && <Icon name={icon} size={sizeClass[size].icon} strokeWidth={iconOnly ? 2 : 2.4} />}
      {children}
    </button>
  )
}
