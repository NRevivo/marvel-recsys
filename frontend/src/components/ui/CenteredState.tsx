import type { ReactNode } from 'react'

/** A message in the middle of an otherwise empty page. */
export function CenteredState({ children }: { children: ReactNode }) {
  return <main className="flex min-h-dvh items-center px-8 pt-16 pb-32">{children}</main>
}
