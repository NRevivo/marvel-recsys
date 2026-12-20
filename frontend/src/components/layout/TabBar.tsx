import { Icon } from '../ui/Icon'
import { NAV_ITEMS, type TabId } from './navigation'

interface TabBarProps {
  active: TabId
  onSelect: (tab: TabId) => void
  onSearch: () => void
}

/** Mobile: floating glass capsule with the tabs, and a separate search circle. */
export function TabBar({ active, onSelect, onSearch }: TabBarProps) {
  return (
    <nav
      aria-label="Tabs"
      className="fixed inset-x-5 bottom-[max(22px,env(safe-area-inset-bottom))] z-30 flex items-center gap-3 md:hidden"
    >
      <div className="glass flex h-16 flex-1 rounded-full p-1">
        {NAV_ITEMS.map((item) => {
          const isActive = item.id === active
          return (
            <button
              key={item.id}
              type="button"
              aria-current={isActive ? 'page' : undefined}
              onClick={() => onSelect(item.id)}
              className={`flex flex-1 flex-col items-center justify-center gap-0.5 rounded-full text-[10px] transition-colors ${
                isActive ? 'bg-white/16 font-semibold text-white' : 'font-medium text-white/75'
              }`}
            >
              <Icon name={item.icon} size={24} strokeWidth={1.8} />
              {item.label}
            </button>
          )
        })}
      </div>
      <button type="button" aria-label="Search" onClick={onSearch} className="glass flex size-16 items-center justify-center rounded-full">
        <Icon name="search" size={24} />
      </button>
    </nav>
  )
}
