import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import type { UserRole } from '@/types/auth'
import { homeFor } from './helpers'

declare module 'vue-router' {
  interface RouteMeta {
    /** Must be signed in. */
    requiresAuth?: boolean
    /** Only for signed-out visitors (login/register). */
    guestOnly?: boolean
    /** Allowed roles; implies requiresAuth. */
    roles?: UserRole[]
    title?: string
  }
}

const ADMIN: UserRole[] = ['admin']

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: () => import('@/layouts/AuthLayout.vue'),
      children: [
        { path: '', redirect: { name: 'login' } },
        { path: 'login', name: 'login', component: () => import('@/views/auth/LoginView.vue'), meta: { guestOnly: true, title: 'Đăng nhập' } },
        { path: 'register', name: 'register', component: () => import('@/views/auth/RegisterView.vue'), meta: { guestOnly: true, title: 'Đăng ký' } },
        // Not guest-only: a signed-in user may also open a reset link from their e-mail.
        { path: 'forgot-password', name: 'forgot-password', component: () => import('@/views/auth/ForgotPasswordView.vue'), meta: { title: 'Quên mật khẩu' } },
        { path: 'reset-password', name: 'reset-password', component: () => import('@/views/auth/ResetPasswordView.vue'), meta: { title: 'Đặt lại mật khẩu' } },
      ],
    },
    {
      path: '/app',
      component: () => import('@/layouts/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', name: 'dashboard', component: () => import('@/views/app/DashboardView.vue'), meta: { title: 'Tổng quan' } },
        { path: 'live', name: 'live', component: () => import('@/views/app/LiveMonitorView.vue'), meta: { title: 'Giám sát trực tiếp' } },
        { path: 'history', name: 'history', component: () => import('@/views/app/HistoryView.vue'), meta: { title: 'Lịch sử & báo cáo' } },
        { path: 'alerts', name: 'alerts', component: () => import('@/views/app/AlertsView.vue'), meta: { title: 'Cảnh báo' } },
        { path: 'devices', name: 'devices', component: () => import('@/views/app/DevicesView.vue'), meta: { title: 'Thiết bị của tôi' } },
        { path: 'settings', name: 'settings', component: () => import('@/views/app/SettingsView.vue'), meta: { title: 'Hồ sơ & bảo mật' } },

        { path: 'admin', name: 'admin', component: () => import('@/views/admin/AdminOverviewView.vue'), meta: { roles: ADMIN, title: 'Tổng quan hệ thống' } },
        { path: 'admin/users', name: 'admin-users', component: () => import('@/views/admin/AdminUsersView.vue'), meta: { roles: ADMIN, title: 'Người dùng' } },
        { path: 'admin/devices', name: 'admin-devices', component: () => import('@/views/admin/AdminDevicesView.vue'), meta: { roles: ADMIN, title: 'Thiết bị' } },
        { path: 'admin/thresholds', name: 'admin-thresholds', component: () => import('@/views/admin/AdminThresholdsView.vue'), meta: { roles: ADMIN, title: 'Ngưỡng cảnh báo' } },
        { path: 'admin/ai-logs', name: 'admin-ai-logs', component: () => import('@/views/admin/AdminAiLogsView.vue'), meta: { roles: ADMIN, title: 'Nhật ký AI' } },
      ],
    },
    { path: '/403', name: 'forbidden', component: () => import('@/views/ForbiddenView.vue'), meta: { title: 'Không có quyền' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: 'Không tìm thấy' } },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to: RouteLocationNormalized) => {
  const auth = useAuthStore()
  await auth.init() // restores session from refresh cookie on first load

  const roles = to.meta.roles
  const needsAuth = to.meta.requiresAuth || (roles && roles.length > 0)

  if (needsAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (roles && auth.user && !roles.includes(auth.user.role)) {
    return { name: 'forbidden' }
  }
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return homeFor(auth.user?.role)
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · PostureAI` : 'PostureAI'
})

export default router
