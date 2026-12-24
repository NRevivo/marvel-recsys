import { useRef, useState } from 'react'
import { Icon } from './Icon'

interface SearchFieldProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  label: string
}

export function SearchField({ value, onChange, placeholder = 'Search', label }: SearchFieldProps) {
  const input = useRef<HTMLInputElement>(null)
  // What is typed shows at once. `value` can come back a moment later, through the page's address, and
  // would otherwise swallow letters of a fast typist and move the cursor.
  const [draft, setDraft] = useState<string | null>(null)
  const shown = draft ?? value
  return (
    <div className="flex h-11 items-center gap-2 rounded-full bg-white/10 pr-1 pl-3.5 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-white">
      <Icon name="search" size={18} strokeWidth={2.2} className="text-white/55" />
      <input
        ref={input}
        type="search"
        aria-label={label}
        placeholder={placeholder}
        value={shown}
        onChange={(e) => {
          setDraft(e.target.value)
          onChange(e.target.value)
        }}
        onBlur={() => setDraft(null)}
        className="h-10 min-w-0 flex-1 border-0 bg-transparent text-[17px] text-white outline-none placeholder:text-white/50 [&::-webkit-search-cancel-button]:hidden"
      />
      {shown && (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => {
            input.current?.focus()
            setDraft('')
            onChange('')
          }}
          className="flex h-11 w-10 shrink-0 items-center justify-center rounded-full text-white/70 hover:text-white"
        >
          <Icon name="close" size={16} />
        </button>
      )}
    </div>
  )
}
