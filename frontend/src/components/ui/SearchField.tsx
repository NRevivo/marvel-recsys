import { Icon } from './Icon'

interface SearchFieldProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  label: string
}

export function SearchField({ value, onChange, placeholder = 'Search', label }: SearchFieldProps) {
  return (
    <div className="flex h-11 items-center gap-2 rounded-full bg-white/10 px-3.5">
      <Icon name="search" size={18} strokeWidth={2.2} className="text-white/55" />
      <input
        type="search"
        aria-label={label}
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-10 min-w-0 flex-1 border-0 bg-transparent text-[17px] text-white outline-none placeholder:text-white/50 [&::-webkit-search-cancel-button]:hidden"
      />
      {value && (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => onChange('')}
          className="flex size-[22px] items-center justify-center rounded-full bg-white/35 text-black"
        >
          <Icon name="close" size={10} strokeWidth={4} />
        </button>
      )}
    </div>
  )
}
