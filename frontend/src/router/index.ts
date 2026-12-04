import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { homeFor } from './helpers'

declare module 'vue-router' {
  interface RouteMeta {
    /** Must be signed in. */
    requiresAuth?: boolean
    /** Only for signed-out visitors (login/register). */
    guestOnly?: boolean
    title?: string
  }
}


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
        { path: 'monitoring', name: 'monitoring', component: () => import('@/views/app/MonitorSettingsView.vue'), meta: { title: 'Cài đặt giám sát' } },
        { path: 'settings', name: 'settings', component: () => import('@/views/app/SettingsView.vue'), meta: { title: 'Hồ sơ & bảo mật' } },

      ],
    },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: 'Không tìm thấy' } },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to: RouteLocationNormalized) => {
  const auth = useAuthStore()
  await auth.init() // restores session from refresh cookie on first load

  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return homeFor()
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · PostureAI` : 'PostureAI'
})

export default router
