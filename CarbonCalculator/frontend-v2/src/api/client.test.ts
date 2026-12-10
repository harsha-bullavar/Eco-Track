import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, request } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('same-origin API client', () => {
  it('uses the Flask session and sends a fresh CSRF token for unsafe requests', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: 'csrf-test' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ success: true }), {
        status: 201,
        headers: { 'Content-Type': 'application/json' },
      }))
    vi.stubGlobal('fetch', fetchMock)

    await request<{ success: boolean }>('/api/v2/activities', {
      method: 'POST',
      body: JSON.stringify({ mode: 'activity' }),
    })

    expect(fetchMock).toHaveBeenCalledTimes(2)
    const csrfCall = fetchMock.mock.calls[0]
    const mutationCall = fetchMock.mock.calls[1]
    if (!csrfCall || !mutationCall) throw new Error('Expected CSRF and API fetch calls.')
    expect(csrfCall[0]).toBe('/api/csrf-token')
    expect(csrfCall[1]).toMatchObject({ credentials: 'same-origin' })
    expect(mutationCall[0]).toBe('/api/v2/activities')
    expect(mutationCall[1]).toMatchObject({
      method: 'POST',
      credentials: 'same-origin',
    })
    expect(new Headers(mutationCall[1]?.headers).get('X-CSRFToken')).toBe('csrf-test')
    expect(new Headers(mutationCall[1]?.headers).get('Content-Type')).toBe('application/json')
  })

  it('signals expired sessions and preserves structured backend errors', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ success: false, code: 'session_expired', message: 'Authentication is required.' }),
      { status: 401, headers: { 'Content-Type': 'application/json' } },
    ))
    vi.stubGlobal('fetch', fetchMock)
    const unauthorized = vi.fn()
    window.addEventListener('ecotrack:unauthorized', unauthorized)

    await expect(request('/api/v2/analytics')).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
      code: 'session_expired',
      message: 'Authentication is required.',
    } satisfies Partial<ApiError>)
    expect(unauthorized).toHaveBeenCalledOnce()

    window.removeEventListener('ecotrack:unauthorized', unauthorized)
  })

  it('reports non-JSON server errors without hiding their HTTP status', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('<html>error</html>', { status: 500 })))

    await expect(request('/api/v2/analytics')).rejects.toMatchObject({
      name: 'ApiError',
      status: 500,
      message: 'The request failed (500).',
    })
  })
})
