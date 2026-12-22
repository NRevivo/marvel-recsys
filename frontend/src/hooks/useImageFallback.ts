import { useState } from 'react'

/**
 * Tracks whether an artwork URL failed to load, so the caller can show the color card instead
 * of a broken image (e.g. on a clone where scripts/fetch_artwork.py has not been run).
 * The failed URL is remembered, so a new URL (another film) is tried again.
 */
export function useImageFallback(url: string | undefined) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  const src = url && url !== failedUrl ? url : undefined
  return { src, onError: () => setFailedUrl(url ?? null) }
}
