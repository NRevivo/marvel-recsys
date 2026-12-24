import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { glassButtonClass } from '../ui/GlassButton'
import { Icon } from '../ui/Icon'

interface MobileHeaderProps {
  title: string
  /**
   * hero: title sits on the left over the hero, moves to the center once the page scrolls past it.
   * page: the page has its own large title; a small centered one fades in once that scrolls away.
   */
  variant?: 'hero' | 'page'
}

const THRESHOLD = { hero: 380, page: 56 }

/** Mobile top bar: no solid bar, just a soft blur that fades in on scroll. */
export function MobileHeader({ title, variant = 'hero' }: MobileHeaderProps) {
  const scrolled = useScrolledPast(THRESHOLD[variant])
  const titleClass =
    variant === 'page'
      ? `absolute left-1/2 -translate-x-1/2 transition-opacity duration-200 ${scrolled ? 'opacity-100' : 'opacity-0'}`
      : scrolled
        ? 'absolute left-1/2 -translate-x-1/2'
        : ''

  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-20 md:hidden">
      <div
        aria-hidden="true"
        className={`scroll-edge absolute inset-x-0 top-0 h-[110px] bg-black/75 transition-opacity duration-300 ${
          scrolled ? 'opacity-100' : 'opacity-0'
        }`}
      />
      <div className="pointer-events-auto relative mx-5 mt-4 flex h-11 items-center justify-between">
        <span aria-hidden={variant === 'page' && !scrolled} className={`text-[17px] font-semibold tracking-[-0.01em] ${titleClass}`}>
          {title}
        </span>
        <span aria-hidden="true" />
        <Link to="/profile" aria-label="Profile" className={`${glassButtonClass('glass', 'sm', true)} size-11!`}>
          <Icon name="profile" size={16} />
        </Link>
      </div>
    </header>
  )
}

function useScrolledPast(threshold: number) {
  const [past, setPast] = useState(false)
  useEffect(() => {
    const onScroll = () => setPast(window.scrollY > threshold)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [threshold])
  return past
}
