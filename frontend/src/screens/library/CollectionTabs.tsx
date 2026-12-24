import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router'
import { COLLECTIONS, type Collection } from '../../data/library'
import { COLLECTION_TEXT } from './collections'

/** The collections as one large line of words. The one that is open is the page's title. */
export function CollectionTabs({ active, counts }: { active: Collection; counts: Record<Collection, number> }) {
  const list = useRef<HTMLUListElement>(null)

  // On a phone the line is wider than the screen: bring the open collection to its start.
  useEffect(() => {
    const link = list.current?.querySelector<HTMLElement>('[aria-current=page]')
    if (!link || !list.current) return
    list.current.scrollTo({ left: link.offsetLeft - parseFloat(getComputedStyle(list.current).paddingLeft) })
  }, [active])

  return (
    <nav aria-label="Collections">
      <ul ref={list} className="no-scrollbar relative m-0 flex list-none gap-6 overflow-x-auto px-5 md:gap-[2.6vw] md:px-14">
        {COLLECTIONS.map((name) => (
          <li key={name} className="shrink-0">
            <NavLink
              to={`/library/${name}`}
              className={({ isActive }) =>
                `flex items-start gap-1.5 py-2 text-[32px] leading-tight font-bold tracking-[-0.03em] whitespace-nowrap transition-colors duration-250 md:text-[clamp(34px,3.9vw,56px)] ${
                  isActive ? 'text-white' : 'text-white/45 hover:text-white/80'
                }`
              }
            >
              {COLLECTION_TEXT[name].label}
              <span className="mt-1 text-[14px] font-semibold tracking-normal md:mt-2 md:text-lg">{counts[name]}</span>
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
