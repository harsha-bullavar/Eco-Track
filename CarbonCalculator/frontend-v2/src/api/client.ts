import type {
  ActivityListResponse,
  ActivityRecord,
  AnalyticsResponse,
  ApiErrorPayload,
  AuthStatus,
  CalculationRequest,
  CalculationResult,
  ChatResponse,
  EstimateListResponse,
  EstimateRecord,
  FactorCatalog,
  RecommendationResponse,
  User,
} from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

async function decodeResponse<T>(response: Response): Promise<T> {
  const text = await response.text()
  let payload: unknown
  try {
    payload = text ? JSON.parse(text) : null
  } catch {
    payload = null
  }

  if (!response.ok) {
    const body = payload as ApiErrorPayload | null
    const message =
      typeof body?.message === 'string'
        ? body.message
        : `The request failed (${response.status}).`
    if (response.status === 401 && typeof window !== 'undefined') {
      window.dispatchEvent(new Event('ecotrack:unauthorized'))
    }
    throw new ApiError(message, response.status, body?.code)
  }
  if (payload === null) {
    throw new ApiError('The server returned an empty response.', response.status)
  }
  return payload as T
}

async function csrfToken(): Promise<string> {
  const response = await fetch('/api/csrf-token', {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  })
  const payload = await decodeResponse<{ csrf_token: string }>(response)
  if (!payload.csrf_token) {
    throw new ApiError('The server did not provide a CSRF token.', response.status)
  }
  return payload.csrf_token
}

export async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase()
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    headers.set('X-CSRFToken', await csrfToken())
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: 'same-origin',
  })
  return decodeResponse<T>(response)
}

export const api = {
  authStatus: () => request<AuthStatus>('/api/auth-status'),
  login: (email: string, password: string) =>
    request<{ success: true; user: User }>('/api/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  register: (name: string, email: string, password: string) =>
    request<{ success: true; message: string }>('/api/register', {
      method: 'POST',
      body: JSON.stringify({ name, email, password }),
    }),
  logout: () =>
    request<{ success: true; message: string }>('/api/logout', { method: 'POST' }),
  factors: () => request<FactorCatalog>('/api/v2/factors'),
  preview: (payload: CalculationRequest) =>
    request<{ success: true; result: CalculationResult }>(
      '/api/v2/calculate',
      { method: 'POST', body: JSON.stringify(payload) },
    ),
  createActivity: (payload: CalculationRequest, idempotencyKey: string) =>
    request<{
      success: true
      activity: ActivityRecord
      idempotent_replay: boolean
    }>('/api/v2/activities', {
      method: 'POST',
      headers: { 'Idempotency-Key': idempotencyKey },
      body: JSON.stringify(payload),
    }),
  activities: (query: URLSearchParams) =>
    request<ActivityListResponse>(`/api/v2/activities?${query.toString()}`),
  activity: (id: number) =>
    request<{ success: true; activity: ActivityRecord }>(`/api/v2/activities/${id}`),
  updateActivity: (id: number, payload: CalculationRequest) =>
    request<{ success: true; activity: ActivityRecord }>(
      `/api/v2/activities/${id}`,
      { method: 'PUT', body: JSON.stringify(payload) },
    ),
  deleteActivity: (id: number) =>
    request<{ success: true; deleted_id: number }>(
      `/api/v2/activities/${id}`,
      { method: 'DELETE' },
    ),
  createEstimate: (payload: CalculationRequest) =>
    request<{ success: true; estimate: EstimateRecord }>('/api/v2/estimates', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  estimates: (page = 1, perPage = 20) =>
    request<EstimateListResponse>(
      `/api/v2/estimates?page=${page}&per_page=${perPage}`,
    ),
  analytics: (
    granularity: 'day' | 'week' | 'month' | 'year',
    startDate?: string,
    endDate?: string,
  ) => {
    const query = new URLSearchParams({ granularity })
    if (startDate) query.set('start_date', startDate)
    if (endDate) query.set('end_date', endDate)
    return request<AnalyticsResponse>(`/api/v2/analytics?${query.toString()}`)
  },
  recommendations: () =>
    request<RecommendationResponse>('/api/v2/recommendations'),
  chat: (message: string) =>
    request<ChatResponse>('/api/v2/chat', {
      method: 'POST',
      body: JSON.stringify({ message }),
    }),
}
