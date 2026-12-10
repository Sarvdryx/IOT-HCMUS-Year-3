// Hàm phụ trợ cho router.
import type { RouteLocationRaw } from 'vue-router'
// Trang đích sau khi đăng nhập.
export function homeFor(): RouteLocationRaw {
  return { name: 'dashboard' }
}
