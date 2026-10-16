import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { authApi } from '@/api/auth'
import { configureAuth } from '@/api/http'
import type { AccessTokenResponse, LoginPayload, RegisterPayload, User } from '@/types/auth'

/**
 * Auth state.
 * - Access token lives ONLY in memory (never localStorage) -> not stealable via XSS persistence.
 * - Session survives reloads through the HttpOnly refresh cookie: `init()` calls /auth/refresh once.
 */
export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(null)
  const user = ref<User | null>(null)
  const initialized = ref(false)
  /** True when the user clicked 'log out' (vs. the session expiring) — drives the login notice. */
  const endedByUser = ref(false)
  let initPromise: Promise<void> | null = null

  const isAuthenticated = computed(() => !!accessToken.value && !!user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')
  const displayName = computed(() => user.value?.full_name || user.value?.username || '')

  function setSession(res: AccessTokenResponse): void {
    endedByUser.value = false
    accessToken.value = res.access_token
    user.value = res.user
  }

  function clear(): void {
    accessToken.value = null
    user.value = null
  }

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

  // Wire the axios interceptors to this store.
  configureAuth({ getToken: () => accessToken.value, refresh, clear })

  /** Restore session on first navigation. Safe to call many times. */
  function init(): Promise<void> {
    initPromise ??= refresh().then(() => {
      initialized.value = true
    })
    return initPromise
  }

  async function login(payload: LoginPayload): Promise<User> {
    const res = await authApi.login(payload)
    setSession(res)
    return res.user
  }

  async function register(payload: RegisterPayload): Promise<User> {
    await authApi.register(payload)
    // Auto sign-in right after a successful registration.
    return login({ identifier: payload.username, password: payload.password })
  }

  /** Server revokes every other session and returns fresh tokens for this one. */
  async function changePassword(current: string, next: string): Promise<void> {
    setSession(await authApi.changePassword(current, next))
  }

  async function updateProfile(fullName: string | null): Promise<void> {
    user.value = await authApi.updateMe({ full_name: fullName })
  }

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
    isAdmin,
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
