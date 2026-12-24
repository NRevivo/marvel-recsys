import { Link, NavLink } from 'react-router'
import { Icon } from '../ui/Icon'
import { FOCUS_SEARCH, NAV_ITEMS } from './navigation'

/** Mobile: floating glass capsule with the tabs, and a separate search circle. */
export function TabBar() {
  return (
    <nav
      aria-label="Tabs"
      className="fixed inset-x-5 bottom-[max(22px,env(safe-area-inset-bottom))] z-30 flex items-center gap-3 md:hidden"
    >
      <div className="glass flex h-16 flex-1 rounded-full p-1">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `flex flex-1 flex-col items-center justify-center gap-0.5 rounded-full text-[11px] transition-colors ${
                isActive ? 'bg-white/16 font-semibold text-white' : 'font-medium text-white/75'
              }`
            }
          >
            <Icon name={item.icon} size={24} strokeWidth={1.8} />
            {item.label}
          </NavLink>
        ))}
      </div>
      <Link to="/explore" state={FOCUS_SEARCH} aria-label="Search" className="glass flex size-16 items-center justify-center rounded-full">
        <Icon name="search" size={24} />
      </Link>
    </nav>
  )
}
