<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '@/components/AppIcon.vue'
import AppLogo from '@/components/AppLogo.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const nav = computed(() => [
  { name: 'dashboard', label: 'Tổng quan', icon: 'chart', show: true },
  { name: 'admin', label: 'Quản trị', icon: 'shield', show: auth.isAdmin },
])

const initials = computed(() =>
  auth.displayName
    .split(/\s+/)
    .filter(Boolean)
    .slice(-2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join(''),
)

async function onLogout(): Promise<void> {
  await auth.logout()
  await router.replace({ name: 'login' })
}
</script>

<template>
  <div class="min-h-dvh bg-slate-50">
    <header class="sticky top-0 z-30 border-b border-slate-200/70 bg-white/80 backdrop-blur-lg">
      <div class="mx-auto flex h-16 max-w-7xl items-center gap-6 px-4 sm:px-6">
        <RouterLink :to="{ name: 'dashboard' }"><AppLogo /></RouterLink>

        <nav class="hidden items-center gap-1 md:flex">
          <template v-for="item in nav" :key="item.name">
            <RouterLink
              v-if="item.show"
              :to="{ name: item.name }"
              class="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
              exact-active-class="bg-teal-50! text-teal-700!"
            >
              <AppIcon :name="item.icon" :size="17" /> {{ item.label }}
            </RouterLink>
          </template>
        </nav>

        <div class="ml-auto flex items-center gap-3">
          <div class="hidden text-right sm:block">
            <p class="text-sm font-semibold text-slate-800">{{ auth.displayName }}</p>
            <p class="text-xs text-slate-500">{{ auth.user?.email }}</p>
          </div>
          <div class="relative grid size-10 place-items-center rounded-full bg-gradient-to-br from-teal-500 to-emerald-600 text-sm font-bold text-white">
            {{ initials }}
            <span
              v-if="auth.isAdmin"
              class="absolute -bottom-1 -right-1 rounded-full bg-amber-400 px-1.5 text-[9px] font-bold uppercase text-amber-950 ring-2 ring-white"
            >
              Admin
            </span>
          </div>
          <button
            class="rounded-lg p-2 text-slate-500 transition hover:bg-rose-50 hover:text-rose-600"
            title="Đăng xuất"
            aria-label="Đăng xuất"
            @click="onLogout"
          >
            <AppIcon name="logout" />
          </button>
        </div>
      </div>

      <!-- mobile nav -->
      <nav class="flex gap-1 overflow-x-auto px-4 pb-2 md:hidden">
        <template v-for="item in nav" :key="item.name">
          <RouterLink
            v-if="item.show"
            :to="{ name: item.name }"
            class="flex shrink-0 items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600"
            exact-active-class="bg-teal-50! text-teal-700!"
          >
            <AppIcon :name="item.icon" :size="16" /> {{ item.label }}
          </RouterLink>
        </template>
      </nav>
    </header>

    <main class="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <RouterView v-slot="{ Component }">
        <Transition name="page" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
  </div>
</template>
