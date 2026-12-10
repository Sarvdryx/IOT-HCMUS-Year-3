// Kiểu dữ liệu tài khoản và xác thực.

// Vai trò người dùng.
export type UserRole = 'user' | 'admin'

// Thông tin người dùng.
export interface User {
  uuid: string
  email: string
  username: string
  full_name: string | null
  role: UserRole
  is_active: boolean
  password_changed_at: string | null
  created_at: string
  updated_at: string
}

// Phản hồi chứa access token.
export interface AccessTokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: User
}

// Dữ liệu đăng nhập.
export interface LoginPayload {
  identifier: string
  password: string
}

// Dữ liệu đăng ký.
export interface RegisterPayload {
  email: string
  username: string
  full_name?: string | null
  password: string
}

// Danh sách người dùng.
export interface UserListResponse {
  items: User[]
  total: number
}

// Thống kê cho admin.
export interface AdminStats {
  total_users: number
  active_users: number
  admins: number
}

// Dữ liệu admin sửa tài khoản.
export interface UserAdminUpdate {
  role?: UserRole
  is_active?: boolean
  full_name?: string | null
}
