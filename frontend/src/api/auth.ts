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

  async updateMe(payload: { full_name: string | null }): Promise<User> {
    const { data } = await http.patch<User>('/users/me', payload)
    return data
  },

  async changePassword(current_password: string, new_password: string): Promise<AccessTokenResponse> {
    const { data } = await http.post<AccessTokenResponse>('/users/me/password', { current_password, new_password })
    return data
  },

  async forgotPassword(email: string): Promise<void> {
    await http.post('/auth/forgot-password', { email })
  },

  async verifyResetToken(token: string): Promise<{ valid: boolean; email_hint: string | null }> {
    const { data } = await http.get<{ valid: boolean; email_hint: string | null }>('/auth/reset-password/verify', {
      params: { token },
    })
    return data
  },

  async resetPassword(token: string, new_password: string): Promise<void> {
    await http.post('/auth/reset-password', { token, new_password })
  },
}
