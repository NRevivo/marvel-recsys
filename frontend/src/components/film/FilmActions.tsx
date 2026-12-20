import { GlassButton } from '../ui/GlassButton'

export interface FilmActionHandlers {
  onLike: () => void
  onDismiss: () => void
  onDetails?: () => void
}

interface FilmActionsProps extends FilmActionHandlers {
  title: string
  /** hero: circle / pill / circle. card: two small pills. wide: two equal pills. */
  layout?: 'hero' | 'card' | 'wide'
}

/** "I'm in" / "Not for me" (+ details). The same actions everywhere a film is offered. */
export function FilmActions({ title, onLike, onDismiss, onDetails, layout = 'hero' }: FilmActionsProps) {
  if (layout === 'card') {
    return (
      <div className="flex flex-wrap gap-2.5">
        <GlassButton variant="primary" size="sm" onClick={onLike}>I'm in</GlassButton>
        <GlassButton variant="quiet" size="sm" onClick={onDismiss}>Not for me</GlassButton>
      </div>
    )
  }

  if (layout === 'wide') {
    return (
      <div className="flex gap-2.5">
        <GlassButton variant="primary" icon="plus" className="flex-1 px-0!" onClick={onLike}>I'm in</GlassButton>
        <GlassButton className="flex-1 px-0!" onClick={onDismiss}>Not for me</GlassButton>
      </div>
    )
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <GlassButton icon="close" aria-label={`Not for me: ${title}`} onClick={onDismiss} className="md:hidden!" />
      <GlassButton variant="primary" icon="plus" onClick={onLike}>I'm in</GlassButton>
      <GlassButton onClick={onDismiss} className="max-md:hidden!">Not for me</GlassButton>
      {onDetails && <GlassButton icon="info" aria-label={`Details: ${title}`} onClick={onDetails} />}
    </div>
  )
}
