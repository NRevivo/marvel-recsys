interface Marker {
  /** 0 = light, 1 = dark. */
  value: number
  label: string
  color?: string
}

interface ToneMeterProps {
  /** The first marker fills the track up to it. */
  markers: Marker[]
  showLegend?: boolean
}

const pct = (v: number) => `${Math.round(Math.min(1, Math.max(0, v)) * 100)}%`

/** Light-to-dark scale. Shows the user's taste, and optionally a film next to it. */
export function ToneMeter({ markers, showLegend = false }: ToneMeterProps) {
  const [first] = markers
  const description = markers.map((m) => `${m.label} ${pct(m.value)} toward dark`).join(', ')

  return (
    <div className="flex flex-col gap-2" role="img" aria-label={`Tone, light to dark: ${description}`}>
      <div className="relative h-1 rounded-full bg-white/14">
        {first && <span className="absolute inset-y-0 left-0 rounded-full bg-white/85" style={{ width: pct(first.value) }} />}
        {markers.map((m) => (
          <span
            key={m.label}
            className="absolute -top-1.5 -ml-2 size-4 rounded-full shadow-[0_2px_6px_rgb(0_0_0/0.4)] ring-2 ring-surface"
            style={{ left: pct(m.value), backgroundColor: m.color ?? '#fff' }}
          />
        ))}
      </div>
      <div className="flex justify-between text-xs text-white/50">
        <span>Light</span>
        {showLegend && (
          <span className="flex gap-3">
            {markers.map((m) => (
              <span key={m.label} className="flex items-center gap-1.5">
                <span className="size-2 rounded-full" style={{ backgroundColor: m.color ?? '#fff' }} />
                {m.label}
              </span>
            ))}
          </span>
        )}
        <span>Dark</span>
      </div>
    </div>
  )
}
