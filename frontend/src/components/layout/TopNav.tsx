import { Link, NavLink } from 'react-router'
import { glassButtonClass } from '../ui/GlassButton'
import { Icon } from '../ui/Icon'
import { FOCUS_SEARCH, NAV_ITEMS } from './navigation'

/** Desktop: brand, tabs in a glass capsule, search and profile. */
export function TopNav() {
  const circle = `${glassButtonClass('glass', 'md', true)} size-12!`
  return (
    <nav aria-label="Main" className="absolute inset-x-14 top-6 z-30 hidden flex-wrap items-center justify-between gap-4 md:flex">
      <Link to="/" className="text-xl font-bold tracking-[-0.02em]">Marvel picks</Link>
      <div className="glass flex h-12 gap-0.5 rounded-full p-1">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `flex items-center rounded-full px-[22px] text-[15px] transition-colors ${
                isActive ? 'bg-white/18 font-semibold' : 'font-medium text-white/80 hover:bg-white/10'
              }`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </div>
      <div className="flex gap-2.5">
        <Link to="/explore" state={FOCUS_SEARCH} aria-label="Search" className={circle}><Icon name="search" size={18} /></Link>
        <Link to="/profile" aria-label="Profile" className={circle}><Icon name="profile" size={18} /></Link>
      </div>
    </nav>
  )
}
