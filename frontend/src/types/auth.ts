export type UserRole = 'user' | 'admin'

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

export interface AccessTokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: User
}

export interface LoginPayload {
  identifier: string // username or email
  password: string
}

export interface RegisterPayload {
  email: string
  username: string
  full_name?: string | null
  password: string
}

export interface UserListResponse {
  items: User[]
  total: number
}

export interface AdminStats {
  total_users: number
  active_users: number
  admins: number
}

export interface UserAdminUpdate {
  role?: UserRole
  is_active?: boolean
  full_name?: string | null
}
