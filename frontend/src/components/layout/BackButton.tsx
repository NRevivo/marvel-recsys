import { useLocation, useNavigate } from 'react-router'
import { GlassButton } from '../ui/GlassButton'

interface BackButtonProps {
  /** Where to go when the page was opened directly and there is nothing to go back to. */
  fallback: string
  className?: string
}

/** Like the browser's back button, but it never leaves the app. */
export function BackButton({ fallback, className = '' }: BackButtonProps) {
  const navigate = useNavigate()
  const { key } = useLocation()
  // React Router calls the first page of a visit "default".
  const back = () => (key === 'default' ? navigate(fallback, { replace: true }) : navigate(-1))
  return <GlassButton icon="back" aria-label="Back" size="sm" className={`size-11! ${className}`} onClick={back} />
}
