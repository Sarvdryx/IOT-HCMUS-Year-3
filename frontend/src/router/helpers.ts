import type { RouteLocationRaw } from 'vue-router'
import type { UserRole } from '@/types/auth'

/** Landing page after sign-in (no admin area: every account lands on its dashboard). */
export function homeFor(_role: UserRole | undefined): RouteLocationRaw {
  return { name: 'dashboard' }
}
