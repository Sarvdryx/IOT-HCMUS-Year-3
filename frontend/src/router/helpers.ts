import type { RouteLocationRaw } from 'vue-router'
import type { UserRole } from '@/types/auth'

/** Landing page after sign-in, per role. */
export function homeFor(role: UserRole | undefined): RouteLocationRaw {
  return role === 'admin' ? { name: 'admin' } : { name: 'dashboard' }
}
