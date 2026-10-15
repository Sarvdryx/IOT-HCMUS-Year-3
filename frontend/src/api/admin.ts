import { http } from './http'
import type { AdminStats, User, UserAdminUpdate, UserListResponse } from '@/types/auth'

export const adminApi = {
  async stats(): Promise<AdminStats> {
    const { data } = await http.get<AdminStats>('/admin/stats')
    return data
  },

  async listUsers(params: { skip?: number; limit?: number; search?: string }): Promise<UserListResponse> {
    const { data } = await http.get<UserListResponse>('/admin/users', { params })
    return data
  },

  async updateUser(uuid: string, payload: UserAdminUpdate): Promise<User> {
    const { data } = await http.patch<User>(`/admin/users/${uuid}`, payload)
    return data
  },
}
