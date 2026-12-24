import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router'
import { COLLECTIONS, type Collection } from '../../data/library'
import { COLLECTION_TEXT } from './collections'

/** The four collections in one capsule, each with its number of titles. */
export function CollectionTabs({ active, counts }: { active: Collection; counts: Record<Collection, number> }) {
  const list = useRef<HTMLUListElement>(null)

  // On a phone the line is wider than the screen: bring the open collection to its start.
  useEffect(() => {
    const link = list.current?.querySelector<HTMLElement>('[aria-current=page]')
    if (!link || !list.current) return
    list.current.scrollTo({ left: link.offsetLeft - parseFloat(getComputedStyle(list.current).paddingLeft) })
  }, [active])

  return (
    <nav aria-label="Collections" className="min-w-0 md:shrink-0">
      <ul ref={list} className="no-scrollbar relative m-0 flex list-none gap-0.5 overflow-x-auto rounded-full bg-white/8 p-1">
        {COLLECTIONS.map((name) => (
          <li key={name} className="shrink-0">
            <NavLink
              to={`/library/${name}`}
              className={({ isActive }) =>
                `flex h-9 items-center pointer-coarse:h-11 gap-1.5 rounded-full px-3.5 text-[15px] whitespace-nowrap transition-colors duration-250 focus-visible:-outline-offset-2 ${
                  isActive ? 'bg-white/18 font-semibold text-white' : 'font-medium text-white/70 hover:text-white'
                }`
              }
            >
              {COLLECTION_TEXT[name].label}
              <span className="text-[13px] font-medium text-white/60 tabular-nums">{counts[name]}</span>
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
