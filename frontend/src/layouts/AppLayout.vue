<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import AppLogo from '@/components/ui/AppLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'

const auth = useAuthStore()
const toast = useToastStore()
const router = useRouter()
const route = useRoute()
const drawerOpen = ref(false)

// Unread alerts badge, refreshed every 30 s and on every page change
const unread = ref(0)
let unreadTimer: number | undefined
async function refreshUnread(): Promise<void> {
  try {
    unread.value = (await iotApi.alerts()).filter((a) => !a.acknowledged).length
  } catch {
    /* keep the last value */
  }
}

// Report Bảng 2.1 chức năng 23: hidden demo switch (sitting time x90) -> Ctrl + Shift + D
async function onKey(e: KeyboardEvent): Promise<void> {
  if (!(e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'd')) return
  e.preventDefault()
  try {
    const current = await iotApi.settings()
    const next = await iotApi.setDemo(!current.demo_mode)
    toast.info(next.demo_mode ? 'Đã BẬT chế độ demo: thời gian ngồi tua nhanh ×90 (45 phút ≈ 30 giây).' : 'Đã TẮT chế độ demo.')
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
onMounted(() => {
  void refreshUnread()
  unreadTimer = window.setInterval(refreshUnread, 30_000)
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  window.clearInterval(unreadTimer)
  window.removeEventListener('keydown', onKey)
})

interface NavItem {
  to: string // route name
  label: string
  icon: string
  badge?: number
}
interface NavGroup {
  title: string
  items: NavItem[]
}

const groups = computed<NavGroup[]>(() => {
  const g: NavGroup[] = [
    {
      title: 'Theo dõi',
      items: [
        { to: 'dashboard', label: 'Tổng quan', icon: 'home' },
        { to: 'live', label: 'Giám sát trực tiếp', icon: 'activity' },
        { to: 'history', label: 'Lịch sử & báo cáo', icon: 'clock' },
        { to: 'alerts', label: 'Cảnh báo', icon: 'bell', badge: unread.value || undefined },
      ],
    },
    {
      title: 'Thiết bị',
      items: [
        { to: 'devices', label: 'Thiết bị của tôi', icon: 'cpu' },
        { to: 'monitoring', label: 'Cài đặt giám sát', icon: 'sliders' },
      ],
    },
    {
      title: 'Tài khoản',
      items: [{ to: 'settings', label: 'Hồ sơ & bảo mật', icon: 'key' }],
    },
  ]
  return g
})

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
    void refreshUnread()
  },
)

async function onLogout(): Promise<void> {
  await auth.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <div class="min-h-dvh bg-canvas lg:grid lg:grid-cols-[16rem_1fr]">
    <!-- Mobile top bar -->
    <header class="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-line bg-surface px-4 lg:hidden">
      <RouterLink :to="{ name: 'dashboard' }"><AppLogo compact /></RouterLink>
      <button class="btn-ghost h-10 w-10 px-0" aria-label="Mở menu" :aria-expanded="drawerOpen" @click="drawerOpen = true">
        <AppIcon name="menu" />
      </button>
    </header>

    <!-- Drawer backdrop (mobile) -->
    <Transition enter-from-class="opacity-0" enter-active-class="transition-opacity" leave-active-class="transition-opacity" leave-to-class="opacity-0">
      <div v-if="drawerOpen" class="fixed inset-0 z-40 bg-ink/40 lg:hidden" @click="drawerOpen = false" />
    </Transition>

    <!-- Sidebar -->
    <aside
      class="fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-line bg-surface transition-transform duration-200 lg:sticky lg:top-0 lg:z-auto lg:h-dvh lg:w-auto lg:translate-x-0"
      :class="drawerOpen ? 'translate-x-0' : '-translate-x-full'"
      aria-label="Điều hướng chính"
    >
      <div class="flex h-16 items-center justify-between border-b border-line px-6">
        <RouterLink :to="{ name: 'dashboard' }"><AppLogo /></RouterLink>
        <button class="btn-ghost h-9 w-9 px-0 lg:hidden" aria-label="Đóng menu" @click="drawerOpen = false"><AppIcon name="x" /></button>
      </div>

      <nav class="flex-1 overflow-y-auto px-3 py-6">
        <div v-for="g in groups" :key="g.title" class="mb-8 last:mb-0">
          <p class="eyebrow mb-2 px-3">{{ g.title }}</p>
          <ul class="space-y-0.5">
            <li v-for="item in g.items" :key="item.to">
              <RouterLink
                :to="{ name: item.to }"
                class="group relative flex h-10 items-center gap-3 rounded-md px-3 text-sm text-muted transition-colors hover:bg-subtle hover:text-ink"
                exact-active-class="bg-subtle font-medium text-ink!"
              >
                <AppIcon :name="item.icon" :size="18" />
                <span class="flex-1 truncate">{{ item.label }}</span>
                <span v-if="item.badge" class="num grid h-5 min-w-5 place-items-center rounded-md bg-alert px-1.5 text-[11px] font-semibold text-white">
                  {{ item.badge }}
                </span>
              </RouterLink>
            </li>
          </ul>
        </div>
      </nav>

      <div class="border-t border-line p-4">
        <div class="flex items-center gap-1">
          <RouterLink
            :to="{ name: 'settings' }"
            class="flex min-w-0 flex-1 items-center gap-3 rounded-md p-2 transition-colors hover:bg-subtle"
            title="Hồ sơ & bảo mật"
          >
            <div class="grid size-9 shrink-0 place-items-center rounded-md bg-ink text-xs font-semibold text-white">{{ initials }}</div>
            <div class="min-w-0 flex-1 leading-tight">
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
