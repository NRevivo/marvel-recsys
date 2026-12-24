import { afterEach, expect, test, vi } from 'vitest'
import { getCatalog, getRecommendations } from './client'

const answer = (body: string, status = 200) =>
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status })))

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

test('returns the catalog', async () => {
  answer('{"usesTmdb": false, "items": []}')
  await expect(getCatalog()).resolves.toEqual({ usesTmdb: false, items: [] })
  expect(fetch).toHaveBeenCalledWith('/api/v1/catalog', expect.anything())
})

test('an error answer keeps its status and code', async () => {
  answer('{"error": {"code": "internal_error", "message": "", "details": []}}', 500)
  await expect(getCatalog()).rejects.toMatchObject({ kind: 'http', status: 500, code: 'internal_error' })
})

test('an error page of a proxy has a status and no code', async () => {
  answer('<h1>Bad gateway</h1>', 502)
  await expect(getCatalog()).rejects.toMatchObject({ kind: 'http', status: 502, code: undefined })
})

test.each(['<!doctype html>', '{}', 'null'])('an answer that is not a catalog is invalid: %s', async (body) => {
  answer(body)
  await expect(getCatalog()).rejects.toMatchObject({ kind: 'invalid' })
})

test('no connection is a network error', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
  await expect(getCatalog()).rejects.toMatchObject({ kind: 'network' })
})

/** A server that never answers; it only reacts to the request being cancelled. */
const neverAnswers = () =>
  vi.stubGlobal('fetch', (_: string, { signal }: { signal: AbortSignal }) =>
    new Promise((_, reject) => {
      const stop = () => reject(signal.reason)
      if (signal.aborted) stop()
      else signal.addEventListener('abort', stop)
    }))

test('a server that does not answer in time is a timeout', async () => {
  neverAnswers()
  vi.spyOn(AbortSignal, 'timeout').mockReturnValue(AbortSignal.abort(new DOMException('', 'TimeoutError')))
  await expect(getCatalog()).rejects.toMatchObject({ kind: 'timeout' })
})

test('cancelling is not reported as a failure of the API', async () => {
  neverAnswers()
  const controller = new AbortController()
  const request = getCatalog(controller.signal)
  controller.abort()
  await expect(request).rejects.toMatchObject({ name: 'AbortError' })
})

test('recommendations are asked for with the picks and hidden titles', async () => {
  answer('{"sections": []}')
  await getRecommendations({ picks: ['tt0290334'], hidden: ['tt3315342'], shelfSize: 6 })
  const [url, { method, body }] = vi.mocked(fetch).mock.calls[0] as [string, { method: string; body: string }]
  expect([url, method]).toEqual(['/api/v1/recommendations/from-picks', 'POST'])
  expect(JSON.parse(body)).toEqual({ picks: ['tt0290334'], hidden: ['tt3315342'], shelfSize: 6 })
})
