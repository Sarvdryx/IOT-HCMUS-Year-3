// Axios dùng chung: gắn access token, tự làm mới token khi gặp 401.
import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'

export const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '/api/v1',
  withCredentials: true,
  timeout: 15_000,
})

// Hàm lấy access token hiện tại.
type TokenGetter = () => string | null
// Hàm làm mới token.
type Refresher = () => Promise<string | null>
// Hàm xóa phiên đăng nhập.
type SessionClearer = () => void

let getToken: TokenGetter = () => null
let refresher: Refresher = async () => null
let clearSession: SessionClearer = () => {}

// Đăng ký các hàm xử lý token từ store xác thực.
export function configureAuth(opts: { getToken: TokenGetter; refresh: Refresher; clear: SessionClearer }): void {
  getToken = opts.getToken
  refresher = opts.refresh
  clearSession = opts.clear
}

let refreshPromise: Promise<string | null> | null = null

// Làm mới token, gộp các lần gọi đồng thời thành một.
function refreshOnce(): Promise<string | null> {
  refreshPromise ??= refresher().finally(() => {
    refreshPromise = null
  })
  return refreshPromise
}

const AUTH_ENDPOINTS = ['/auth/']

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

export { getErrorMessage } from './errors'
