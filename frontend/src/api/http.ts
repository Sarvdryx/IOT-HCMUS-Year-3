import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

/**
 * Shared axios instance.
 *  - Attaches the in-memory access token to every request.
 *  - On 401, performs ONE refresh (HttpOnly cookie) shared by all concurrent requests,
 *    then retries the original request. If refresh fails, the session is cleared.
 *
 * The token getter / refresher are injected by the auth store (see stores/auth.ts) to
 * avoid a circular import between this module and Pinia.
 */
export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v1',
  withCredentials: true,
  timeout: 15_000,
})

type TokenGetter = () => string | null
type Refresher = () => Promise<string | null>
type SessionClearer = () => void

let getToken: TokenGetter = () => null
let refresher: Refresher = async () => null
let clearSession: SessionClearer = () => {}

export function configureAuth(opts: { getToken: TokenGetter; refresh: Refresher; clear: SessionClearer }): void {
  getToken = opts.getToken
  refresher = opts.refresh
  clearSession = opts.clear
}

let refreshPromise: Promise<string | null> | null = null

function refreshOnce(): Promise<string | null> {
  refreshPromise ??= refresher().finally(() => {
    refreshPromise = null
  })
  return refreshPromise
}

const AUTH_ENDPOINTS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout']

http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getToken()
  if (token && !config.headers.has('Authorization')) {
    config.headers.set('Authorization', `Bearer ${token}`)
  }
  return config
})

http.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined
    const isAuthCall = AUTH_ENDPOINTS.some((p) => original?.url?.includes(p))

    if (error.response?.status === 401 && original && !original._retry && !isAuthCall) {
      original._retry = true
      const newToken = await refreshOnce()
      if (newToken) {
        original.headers.set('Authorization', `Bearer ${newToken}`)
        return http(original)
      }
      clearSession()
    }
    return Promise.reject(error)
  },
)

/** Turn any API error into a human-readable (Vietnamese-friendly) message. */
export function getErrorMessage(err: unknown, fallback = 'Đã có lỗi xảy ra. Vui lòng thử lại.'): string {
  if (axios.isAxiosError(err)) {
    if (!err.response) return 'Không thể kết nối tới máy chủ.'
    const detail = (err.response.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      // FastAPI / Pydantic 422 validation errors
      const first = detail[0] as { msg?: string; loc?: unknown[] }
      const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : ''
      const msg = (first.msg ?? '').replace(/^Value error, /, '')
      return field && field !== 'body' ? `${field}: ${msg}` : msg || fallback
    }
  }
  return fallback
}
