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

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: () => import('@/layouts/AuthLayout.vue'),
      meta: { guestOnly: true },
      children: [
        { path: '', redirect: { name: 'login' } },
        { path: 'login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { guestOnly: true, title: 'Đăng nhập' } },
        { path: 'register', name: 'register', component: () => import('@/views/RegisterView.vue'), meta: { guestOnly: true, title: 'Đăng ký' } },
      ],
    },
    {
      path: '/app',
      component: () => import('@/layouts/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { requiresAuth: true, title: 'Tổng quan' } },
        {
          path: 'admin',
          name: 'admin',
          component: () => import('@/views/admin/AdminUsersView.vue'),
          meta: { requiresAuth: true, roles: ['admin'], title: 'Quản trị' },
        },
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
