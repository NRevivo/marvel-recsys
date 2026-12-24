import { Icon } from './Icon'

interface SelectProps<T extends string> {
  label: string
  value: T
  options: readonly { value: T; label: string }[]
  onChange: (value: T) => void
  /** Not the usual choice: it stands out, so a short list is never a mystery. */
  isSet?: boolean
}

/**
 * A capsule that opens the system's own menu: a wheel or sheet on a phone, arrow keys and typing on a
 * keyboard. The real select lies invisible on top, so the capsule is only as wide as its text.
 */
export function Select<T extends string>({ label, value, options, onChange, isSet = false }: SelectProps<T>) {
  return (
    <span className={`relative flex h-11 shrink-0 items-center gap-1.5 rounded-full pr-3 pl-4 text-[15px] font-medium whitespace-nowrap transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-white ${isSet ? 'bg-white/20 shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.4)]' : 'bg-white/8 text-white/85 hover:bg-white/14'}`}>
      <span aria-hidden="true">{options.find((option) => option.value === value)?.label}</span>
      <Icon name="down" size={14} strokeWidth={2.4} className="text-white/60" />
      <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value as T)} className="absolute inset-0 size-full cursor-pointer appearance-none opacity-0">
        {options.map((option) => (
          <option key={option.value} value={option.value} className="bg-panel text-white">{option.label}</option>
        ))}
      </select>
    </span>
  )
}
