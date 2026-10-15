import { http } from './http'
import type { AccessTokenResponse, LoginPayload, RegisterPayload, User } from '@/types/auth'

export const authApi = {
  async login({ identifier, password }: LoginPayload): Promise<AccessTokenResponse> {
    // OAuth2 password flow expects form-encoded `username` + `password`.
    const body = new URLSearchParams({ username: identifier, password })
    const { data } = await http.post<AccessTokenResponse>('/auth/login', body)
    return data
  },

  async register(payload: RegisterPayload): Promise<User> {
    const { data } = await http.post<User>('/auth/register', payload)
    return data
  },

  async refresh(): Promise<AccessTokenResponse> {
    const { data } = await http.post<AccessTokenResponse>('/auth/refresh')
    return data
  },

  async logout(): Promise<void> {
    await http.post('/auth/logout')
  },

  async me(): Promise<User> {
    const { data } = await http.get<User>('/users/me')
    return data
  },
}
