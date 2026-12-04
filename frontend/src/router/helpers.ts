import type { RouteLocationRaw } from 'vue-router'
/** Landing page after sign-in: every account lands on its own dashboard. */
export function homeFor(): RouteLocationRaw {
  return { name: 'dashboard' }
}
