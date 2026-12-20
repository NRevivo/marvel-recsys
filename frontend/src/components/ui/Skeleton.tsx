interface SkeletonProps {
  className?: string
}

/** Grey placeholder block with a shimmer. Size and shape come from className. */
export function Skeleton({ className = '' }: SkeletonProps) {
  return <span aria-hidden="true" className={`skeleton block ${className}`} />
}
