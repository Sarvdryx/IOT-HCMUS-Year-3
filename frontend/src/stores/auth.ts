// Store đăng nhập: access token chỉ giữ trong bộ nhớ, refresh token nằm trong cookie HttpOnly.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi } from '@/api/auth'
import { configureAuth } from '@/api/http'
import type { AccessTokenResponse, LoginPayload, RegisterPayload, User } from '@/types/auth'

// Trạng thái đăng nhập và các hành động tài khoản.
export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null)
  const user = ref<User | null>(null)
  const initialized = ref(false)
  const endedByUser = ref(false)
  let initPromise: Promise<void> | null = null

  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const displayName = computed(() => user.value?.full_name || user.value?.username || '')

  // Lưu token và người dùng.
  function setSession(res: AccessTokenResponse): void {
    endedByUser.value = false
    accessToken.value = res.access_token
    user.value = res.user
  }

  // Xóa phiên.
  function clear(): void {
    accessToken.value = null
    user.value = null
  }

  // Làm mới token.
  async function refresh(): Promise<string | null> {
    try {
      const res = await authApi.refresh()
      setSession(res)
      return res.access_token
    } catch {
      clear()
      return null
    }
  }

  configureAuth({ getToken: () => accessToken.value, refresh, clear })

  // Khôi phục phiên ở lần điều hướng đầu.
  function init(): Promise<void> {
    initPromise ??= refresh().then(() => {
      initialized.value = true
    })
    return initPromise
  }

  // Đăng nhập.
  async function login(payload: LoginPayload): Promise<User> {
    const res = await authApi.login(payload)
    setSession(res)
    return res.user
  }

  // Đăng ký.
  async function register(payload: RegisterPayload): Promise<User> {
    await authApi.register(payload)
    return login({ identifier: payload.username, password: payload.password })
  }

  // Đổi mật khẩu và nhận token mới.
  async function changePassword(current: string, next: string): Promise<void> {
    setSession(await authApi.changePassword(current, next))
  }

  // Cập nhật hồ sơ.
  async function updateProfile(fullName: string | null): Promise<void> {
    user.value = await authApi.updateMe({ full_name: fullName })
  }

  // Đăng xuất.
  async function logout(): Promise<void> {
    endedByUser.value = true
    try {
      await authApi.logout()
    } finally {
      clear()
    }
  }

  return {
    accessToken,
    user,
    initialized,
    endedByUser,
    isAuthenticated,
    displayName,
    init,
    login,
    register,
    logout,
    refresh,
    clear,
    changePassword,
    updateProfile,
  }
})
