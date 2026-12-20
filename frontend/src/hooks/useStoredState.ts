import { useEffect, useState } from 'react'

/**
 * useState that survives a reload, kept in localStorage.
 * Picks and likes live on the device until there are user accounts.
 */
export function useStoredState<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key)
      return raw === null ? initial : (JSON.parse(raw) as T)
    } catch {
      return initial
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Storage full or blocked: the app still works for this visit.
    }
  }, [key, value])

  return [value, setValue] as const
}
