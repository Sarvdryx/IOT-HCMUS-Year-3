<!-- Bố cục trang sau đăng nhập: thanh menu thu gọn được, số cảnh báo chưa đọc, phím tắt demo. -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import AppIcon from '@/components/ui/AppIcon.vue'
import AppLogo from '@/components/ui/AppLogo.vue'
import { useAlertFeedStore } from '@/stores/alertFeed'
import { useAuthStore } from '@/stores/auth'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import { useToastStore } from '@/stores/toast'
import { demoSummary } from '@/utils/demo'

const auth = useAuthStore()
const toast = useToastStore()
const router = useRouter()
const route = useRoute()
const drawerOpen = ref(false)

// Thu gọn sidebar thành dải icon trên màn hình lớn, nhớ lựa chọn giữa các lần mở.
const COLLAPSE_KEY = 'postureai.sidebarCollapsed'
const collapsed = ref(localStorage.getItem(COLLAPSE_KEY) === '1')
watch(collapsed, (v) => localStorage.setItem(COLLAPSE_KEY, v ? '1' : '0'))

const alertFeed = useAlertFeedStore()
const monitorSettings = useMonitorSettingsStore()

// Phím Ctrl Shift D bật tắt chế độ demo.
async function onKey(e: KeyboardEvent): Promise<void> {
  if (!(e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'd')) return
  e.preventDefault()
  try {
    const next = await monitorSettings.toggleDemo()
    toast.info(next.demo_mode ? `Đã BẬT chế độ demo: ${demoSummary(next).toLowerCase()}` : 'Đã TẮT chế độ demo')
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
onMounted(() => {
  alertFeed.start()
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  alertFeed.stop()
  window.removeEventListener('keydown', onKey)
})

// Một mục menu.
interface NavItem {
  to: string
  label: string
  icon: string
  badge?: number
}
const nav = computed<NavItem[]>(() => [
  { to: 'dashboard', label: 'Giám sát', icon: 'activity' },
  { to: 'history', label: 'Lịch sử', icon: 'clock', badge: alertFeed.badge || undefined },
  { to: 'settings', label: 'Cài đặt', icon: 'sliders' },
])

const initials = computed(() =>
  auth.displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(-2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join(''),
)

watch(
  () => route.fullPath,
  () => {
    drawerOpen.value = false
    void alertFeed.poll()
  },
)

// Đăng xuất và về trang đăng nhập.
async function onLogout(): Promise<void> {
  await auth.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <div
    class="min-h-dvh bg-canvas transition-[grid-template-columns] duration-200 lg:grid"
    :class="collapsed ? 'lg:grid-cols-[4.5rem_1fr]' : 'lg:grid-cols-[16rem_1fr]'"
  >
    <header class="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-surface px-4 lg:hidden">
      <RouterLink :to="{ name: 'dashboard' }"><AppLogo compact /></RouterLink>
      <button class="btn-ghost h-10 w-10 px-0" aria-label="Mở menu" :aria-expanded="drawerOpen" @click="drawerOpen = true">
        <AppIcon name="menu" />
      </button>
    </header>

    <Transition enter-from-class="opacity-0" enter-active-class="transition-opacity" leave-active-class="transition-opacity" leave-to-class="opacity-0">
      <div v-if="drawerOpen" class="fixed inset-0 z-40 bg-ink/40 lg:hidden" @click="drawerOpen = false" />
    </Transition>

    <aside
      class="fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-line bg-surface transition-transform duration-200 lg:sticky lg:top-0 lg:z-auto lg:h-dvh lg:w-auto lg:translate-x-0"
      :class="drawerOpen ? 'translate-x-0' : '-translate-x-full'"
      aria-label="Điều hướng chính"
    >
      <button
        class="absolute top-1/2 -right-3.5 z-10 hidden size-7 -translate-y-1/2 place-items-center rounded-full border border-line bg-surface text-muted transition-colors hover:border-ink hover:text-ink lg:grid"
        :aria-label="collapsed ? 'Mở rộng thanh menu' : 'Thu gọn thanh menu'"
        :title="collapsed ? 'Mở rộng thanh menu' : 'Thu gọn thanh menu'"
        @click="collapsed = !collapsed"
      >
        <AppIcon :name="collapsed ? 'chevronRight' : 'chevronLeft'" :size="14" />
      </button>
      <div class="flex h-16 items-center justify-between border-b border-line px-6" :class="{ 'lg:justify-center lg:px-0': collapsed }">
        <RouterLink :to="{ name: 'dashboard' }">
          <span :class="{ 'lg:hidden': collapsed }"><AppLogo /></span>
          <span v-if="collapsed" class="hidden lg:block"><AppLogo compact /></span>
        </RouterLink>
        <button class="btn-ghost h-9 w-9 px-0 lg:hidden" aria-label="Đóng menu" @click="drawerOpen = false"><AppIcon name="x" /></button>
      </div>

      <nav class="flex-1 overflow-y-auto px-3 py-6" :class="{ 'lg:px-2': collapsed }">
        <ul class="space-y-0.5">
          <li v-for="item in nav" :key="item.to">
            <RouterLink
              :to="{ name: item.to }"
              class="group relative flex h-10 items-center gap-3 rounded-md px-3 text-sm text-muted transition-colors hover:bg-subtle hover:text-ink"
              :class="{ 'lg:justify-center lg:px-0': collapsed }"
              exact-active-class="bg-subtle font-medium text-ink!"
              :title="collapsed ? item.label : undefined"
            >
              <AppIcon :name="item.icon" :size="18" class="shrink-0" />
              <span class="flex-1 truncate" :class="{ 'lg:sr-only': collapsed }">{{ item.label }}</span>
              <span
                v-if="item.badge"
                class="num grid h-5 min-w-5 place-items-center rounded-md bg-alert px-1.5 text-[11px] font-semibold text-white"
                :class="{ 'lg:absolute lg:top-0.5 lg:right-1 lg:h-4 lg:min-w-4 lg:px-1 lg:text-[10px]': collapsed }"
              >
                {{ item.badge }}
              </span>
            </RouterLink>
          </li>
        </ul>
      </nav>

      <div class="border-t border-line p-4" :class="{ 'lg:px-2': collapsed }">
        <div class="flex items-center gap-1" :class="{ 'lg:flex-col': collapsed }">
          <RouterLink
            :to="{ name: 'settings', query: { tab: 'account' } }"
            class="flex min-w-0 flex-1 items-center gap-3 rounded-md p-2 transition-colors hover:bg-subtle"
            :class="{ 'lg:flex-none': collapsed }"
            title="Tài khoản"
          >
            <div class="grid size-9 shrink-0 place-items-center rounded-md bg-ink text-xs font-semibold text-white">{{ initials }}</div>
            <div class="min-w-0 flex-1 leading-tight" :class="{ 'lg:hidden': collapsed }">
              <p class="truncate text-sm font-medium text-ink">{{ auth.displayName }}</p>
              <p class="truncate text-xs text-muted">{{ auth.user?.email }}</p>
            </div>
          </RouterLink>
          <button class="btn-ghost h-9 w-9 shrink-0 px-0 hover:text-alert" title="Đăng xuất" aria-label="Đăng xuất" @click="onLogout">
            <AppIcon name="logout" :size="18" />
          </button>
        </div>
      </div>
    </aside>

    <main class="min-w-0">
      <div class="mx-auto max-w-[88rem] px-4 py-8 sm:px-8 lg:px-12 lg:py-12">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </div>
    </main>
  </div>
</template>
