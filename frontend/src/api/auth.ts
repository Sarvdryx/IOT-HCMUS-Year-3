// Gọi API xác thực và tài khoản.
import { http } from './http'
import type { AccessTokenResponse, LoginPayload, RegisterPayload, User } from '@/types/auth'

export const authApi = {
  // Đăng nhập.
  async login({ identifier, password }: LoginPayload): Promise<AccessTokenResponse> {
    const body = new URLSearchParams({ username: identifier, password })
    const { data } = await http.post<AccessTokenResponse>('/auth/login', body)
    return data
  },

  // Đăng ký.
  async register(payload: RegisterPayload): Promise<User> {
    const { data } = await http.post<User>('/auth/register', payload)
    return data
  },

  // Làm mới access token bằng cookie.
  async refresh(): Promise<AccessTokenResponse> {
    const { data } = await http.post<AccessTokenResponse>('/auth/refresh')
    return data
  },

  // Đăng xuất.
  async logout(): Promise<void> {
    await http.post('/auth/logout')
  },

  // Lấy thông tin tài khoản.
  async me(): Promise<User> {
    const { data } = await http.get<User>('/users/me')
    return data
  },

  // Cập nhật hồ sơ.
  async updateMe(payload: { full_name: string | null }): Promise<User> {
    const { data } = await http.patch<User>('/users/me', payload)
    return data
  },

  // Đổi mật khẩu.
  async changePassword(current_password: string, new_password: string): Promise<AccessTokenResponse> {
    const { data } = await http.post<AccessTokenResponse>('/users/me/password', { current_password, new_password })
    return data
  },

  // Gửi yêu cầu quên mật khẩu.
  async forgotPassword(email: string): Promise<void> {
    await http.post('/auth/forgot-password', { email })
  },

  async verifyResetToken(token: string): Promise<{ valid: boolean; email_hint: string | null }> {
    const { data } = await http.get<{ valid: boolean; email_hint: string | null }>('/auth/reset-password/verify', {
      params: { token },
    })
    return data
  },

  // Đặt lại mật khẩu bằng token.
  async resetPassword(token: string, new_password: string): Promise<void> {
    await http.post('/auth/reset-password', { token, new_password })
  },
}
