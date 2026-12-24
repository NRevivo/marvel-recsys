import type { components, paths } from './schema'

/** Types of the API's bodies, generated from openapi.json (`npm run api:types`). */
export type Schemas = components['schemas']

/** The body of a 200 answer. A path or field that changes in the contract fails the build. */
type Body<Operation> = Operation extends { responses: { 200: { content: { 'application/json': infer B } } } } ? B : never

/** Long enough for a server that has to start first. */
const TIMEOUT_MS = 30_000

/**
 * Why a request failed.
 * - network: no answer at all
 * - timeout: no answer in time
 * - http: an error answer; `status` and, when the API sent it, `code`
 * - invalid: an answer that is not from our API, e.g. an HTML page
 */
export class ApiError extends Error {
  readonly kind: 'network' | 'timeout' | 'http' | 'invalid'
  readonly status?: number
  readonly code?: string

  constructor(kind: ApiError['kind'], status?: number, code?: string) {
    super([`API request failed: ${kind}`, status, code].filter(Boolean).join(' '))
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
    this.code = code
  }
}

/** Every title. Rejects with ApiError, or with the signal's reason when the caller cancels. */
export async function getCatalog(signal?: AbortSignal) {
  const path = '/api/v1/catalog' satisfies keyof paths
  const body = await request<Body<paths[typeof path]['get']>>(path, { signal })
  if (!Array.isArray(body?.items)) throw new ApiError('invalid')
  return body
}

/** The main characters of a title and the titles related to it. Rejects like getCatalog. */
export async function getTitleDetails(id: string, signal?: AbortSignal) {
  const path = '/api/v1/titles/{title_id}' satisfies keyof paths
  const body = await request<Body<paths[typeof path]['get']>>(path.replace('{title_id}', encodeURIComponent(id)), { signal })
  if (!Array.isArray(body?.cast) || !Array.isArray(body.related?.titleIds)) throw new ApiError('invalid')
  return body
}

/** The For you page. Rejects like getCatalog. */
export async function getRecommendations(picks: Schemas['PicksRequest'], signal?: AbortSignal) {
  const path = '/api/v1/recommendations/from-picks' satisfies keyof paths
  const body = await request<Body<paths[typeof path]['post']>>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(picks),
    signal,
  })
  if (!Array.isArray(body?.sections)) throw new ApiError('invalid')
  return body
}

/** The address is always on our own site; Vite (vite.config.ts) or the host forwards /api. */
async function request<T>(path: string, { signal, ...init }: RequestInit): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS)
  // AbortSignal.any would do this, but it needs Safari 17.4.
  const either = new AbortController()
  for (const source of [timeout, signal]) {
    if (source?.aborted) either.abort(source.reason)
    source?.addEventListener('abort', () => either.abort(source.reason), { once: true })
  }
  // Reading the body can fail in the same ways as the request itself, so both are inside.
  try {
    const response = await fetch(path, { ...init, signal: either.signal })
    const text = await response.text()
    if (!response.ok) throw new ApiError('http', response.status, errorCode(text))
    return parse(text) as T
  } catch (error) {
    if (error instanceof ApiError || signal?.aborted) throw error
    throw new ApiError(timeout.aborted ? 'timeout' : 'network')
  }
}

function parse(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    throw new ApiError('invalid')
  }
}

/** The code in {"error": {"code": ...}}. Undefined when something else answered, e.g. a proxy. */
function errorCode(text: string): string | undefined {
  try {
    return (JSON.parse(text) as Partial<Schemas['ErrorResponse']>).error?.code
  } catch {
    return undefined
  }
}
