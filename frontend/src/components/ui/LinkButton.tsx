import type { ReactNode } from 'react'
import { Link, type LinkProps } from 'react-router'
import { glassButtonClass } from './GlassButton'

interface LinkButtonProps extends LinkProps {
  variant?: 'primary' | 'quiet'
  size?: 'sm' | 'md'
  children: ReactNode
}

/** Looks like GlassButton and leads to another page. */
export function LinkButton({ variant = 'primary', size = 'md', className = '', ...rest }: LinkButtonProps) {
  return <Link className={`${glassButtonClass(variant, size)} ${className}`} {...rest} />
}
