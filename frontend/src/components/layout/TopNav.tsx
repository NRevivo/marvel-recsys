import { GlassButton } from '../ui/GlassButton'
import { NAV_ITEMS, type TabId } from './navigation'

interface TopNavProps {
  active: TabId
  onSelect: (tab: TabId) => void
  onSearch: () => void
  onProfile: () => void
}

/** Desktop: brand, tabs in a glass capsule, search and profile. */
export function TopNav({ active, onSelect, onSearch, onProfile }: TopNavProps) {
  return (
    <nav aria-label="Main" className="absolute inset-x-14 top-6 z-30 hidden flex-wrap items-center justify-between gap-4 md:flex">
      <span className="text-xl font-bold tracking-[-0.02em]">Marvel picks</span>
      <div className="glass flex h-12 gap-0.5 rounded-full p-1">
        {NAV_ITEMS.map((item) => {
          const isActive = item.id === active
          return (
            <button
              key={item.id}
              type="button"
              aria-current={isActive ? 'page' : undefined}
              onClick={() => onSelect(item.id)}
              className={`rounded-full px-[22px] text-[15px] transition-colors ${
                isActive ? 'bg-white/18 font-semibold' : 'font-medium text-white/80 hover:bg-white/10'
              }`}
            >
              {item.label}
            </button>
          )
        })}
      </div>
      <div className="flex gap-2.5">
        <GlassButton icon="search" aria-label="Search" size="md" className="size-12!" onClick={onSearch} />
        <GlassButton icon="profile" aria-label="About and settings" size="md" className="size-12!" onClick={onProfile} />
      </div>
    </nav>
  )
}
