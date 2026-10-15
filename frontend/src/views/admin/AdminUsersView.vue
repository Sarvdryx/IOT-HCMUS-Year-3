<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { adminApi } from '@/api/admin'
import { getErrorMessage } from '@/api/http'
import AppIcon from '@/components/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import type { AdminStats, User, UserAdminUpdate, UserRole } from '@/types/auth'

const auth = useAuthStore()

const stats = ref<AdminStats | null>(null)
const users = ref<User[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const search = ref('')
const loading = ref(false)
const savingId = ref<string | null>(null)
const toast = ref<{ kind: 'ok' | 'err'; text: string } | null>(null)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function notify(kind: 'ok' | 'err', text: string): void {
  toast.value = { kind, text }
  window.setTimeout(() => (toast.value = null), 3500)
}

async function loadStats(): Promise<void> {
  try {
    stats.value = await adminApi.stats()
  } catch (err) {
    notify('err', getErrorMessage(err))
  }
}

async function loadUsers(): Promise<void> {
  loading.value = true
  try {
    const res = await adminApi.listUsers({
      skip: (page.value - 1) * pageSize,
      limit: pageSize,
      search: search.value.trim() || undefined,
    })
    users.value = res.items
    total.value = res.total
  } catch (err) {
    notify('err', getErrorMessage(err))
  } finally {
    loading.value = false
  }
}

let debounce: number | undefined
watch(search, () => {
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => {
    page.value = 1
    void loadUsers()
  }, 300)
})
watch(page, () => void loadUsers())

async function update(u: User, patch: UserAdminUpdate): Promise<void> {
  savingId.value = u.uuid
  try {
    const updated = await adminApi.updateUser(u.uuid, patch)
    users.value = users.value.map((x) => (x.uuid === updated.uuid ? updated : x))
    notify('ok', `Đã cập nhật ${updated.username}`)
    void loadStats()
  } catch (err) {
    notify('err', getErrorMessage(err))
  } finally {
    savingId.value = null
  }
}

function onRoleChange(u: User, e: Event): void {
  const role = (e.target as HTMLSelectElement).value as UserRole
  if (role !== u.role) void update(u, { role })
}

const isSelf = (u: User): boolean => u.uuid === auth.user?.uuid
const fmtDate = (iso: string): string => new Date(iso).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })

onMounted(() => {
  void loadStats()
  void loadUsers()
})

const statCards = computed(() => [
  { label: 'Tổng người dùng', value: stats.value?.total_users, icon: 'users', tone: 'bg-teal-50 text-teal-600' },
  { label: 'Đang hoạt động', value: stats.value?.active_users, icon: 'check', tone: 'bg-emerald-50 text-emerald-600' },
  { label: 'Quản trị viên', value: stats.value?.admins, icon: 'shield', tone: 'bg-amber-50 text-amber-600' },
])
</script>

<template>
  <div class="space-y-8">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p class="text-sm font-semibold uppercase tracking-wider text-amber-600">Khu vực quản trị</p>
        <h1 class="text-3xl font-extrabold tracking-tight text-slate-900">Quản lý người dùng</h1>
      </div>
    </header>

    <section class="grid gap-4 sm:grid-cols-3">
      <div v-for="s in statCards" :key="s.label" class="card flex items-center gap-4">
        <div class="grid size-12 place-items-center rounded-xl" :class="s.tone"><AppIcon :name="s.icon" :size="22" /></div>
        <div>
          <p class="text-sm text-slate-500">{{ s.label }}</p>
          <p class="text-2xl font-bold text-slate-900">
            <span v-if="s.value !== undefined">{{ s.value }}</span>
            <span v-else class="inline-block h-7 w-10 animate-pulse rounded bg-slate-200 align-middle" />
          </p>
        </div>
      </div>
    </section>

    <section class="card overflow-hidden p-0!">
      <div class="flex flex-wrap items-center gap-3 border-b border-slate-100 p-4">
        <div class="relative w-full max-w-sm">
          <AppIcon name="search" :size="18" class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            v-model="search"
            type="search"
            placeholder="Tìm theo email, username, họ tên…"
            class="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-3 text-sm focus:border-teal-500 focus:outline-none focus:ring-4 focus:ring-teal-500/15"
          />
        </div>
        <p class="ml-auto text-sm text-slate-500">{{ total }} người dùng</p>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full min-w-[720px] text-left text-sm">
          <thead class="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
            <tr>
              <th class="px-4 py-3 font-semibold">Người dùng</th>
              <th class="px-4 py-3 font-semibold">Vai trò</th>
              <th class="px-4 py-3 font-semibold">Trạng thái</th>
              <th class="px-4 py-3 font-semibold">Ngày tạo</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100" :class="{ 'opacity-50': loading }">
            <tr v-for="u in users" :key="u.uuid" class="transition hover:bg-slate-50/70">
              <td class="px-4 py-3">
                <div class="flex items-center gap-3">
                  <div class="grid size-9 shrink-0 place-items-center rounded-full bg-slate-100 font-semibold text-slate-600">
                    {{ u.username.slice(0, 1).toUpperCase() }}
                  </div>
                  <div class="min-w-0">
                    <p class="truncate font-semibold text-slate-800">
                      {{ u.full_name || u.username }}
                      <span v-if="isSelf(u)" class="ml-1 rounded bg-teal-50 px-1.5 py-0.5 text-[10px] font-bold text-teal-700">BẠN</span>
                    </p>
                    <p class="truncate text-xs text-slate-500">@{{ u.username }} · {{ u.email }}</p>
                  </div>
                </div>
              </td>
              <td class="px-4 py-3">
                <select
                  :value="u.role"
                  :disabled="isSelf(u) || savingId === u.uuid"
                  class="rounded-lg border px-2.5 py-1.5 text-xs font-semibold focus:outline-none focus:ring-4 focus:ring-teal-500/15 disabled:cursor-not-allowed disabled:opacity-60"
                  :class="u.role === 'admin' ? 'border-amber-200 bg-amber-50 text-amber-700' : 'border-slate-200 bg-white text-slate-700'"
                  @change="onRoleChange(u, $event)"
                >
                  <option value="user">User</option>
                  <option value="admin">Admin</option>
                </select>
              </td>
              <td class="px-4 py-3">
                <button
                  type="button"
                  role="switch"
                  :aria-checked="u.is_active"
                  :disabled="isSelf(u) || savingId === u.uuid"
                  class="relative inline-flex h-6 w-11 items-center rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-60"
                  :class="u.is_active ? 'bg-emerald-500' : 'bg-slate-300'"
                  :title="u.is_active ? 'Đang hoạt động — nhấn để khóa' : 'Đã khóa — nhấn để mở'"
                  @click="update(u, { is_active: !u.is_active })"
                >
                  <span class="inline-block size-5 rounded-full bg-white shadow transition-transform" :class="u.is_active ? 'translate-x-5.5' : 'translate-x-0.5'" />
                </button>
              </td>
              <td class="px-4 py-3 text-slate-500">{{ fmtDate(u.created_at) }}</td>
            </tr>
            <tr v-if="!loading && users.length === 0">
              <td colspan="4" class="px-4 py-12 text-center text-slate-400">Không tìm thấy người dùng nào.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-sm">
        <span class="text-slate-500">Trang {{ page }} / {{ totalPages }}</span>
        <div class="flex gap-2">
          <button class="rounded-lg border border-slate-200 px-3 py-1.5 font-medium transition hover:bg-slate-50 disabled:opacity-40" :disabled="page <= 1" @click="page--">
            Trước
          </button>
          <button class="rounded-lg border border-slate-200 px-3 py-1.5 font-medium transition hover:bg-slate-50 disabled:opacity-40" :disabled="page >= totalPages" @click="page++">
            Sau
          </button>
        </div>
      </div>
    </section>

    <Transition
      enter-from-class="translate-y-4 opacity-0"
      enter-active-class="transition duration-200"
      leave-active-class="transition duration-200"
      leave-to-class="translate-y-4 opacity-0"
    >
      <div
        v-if="toast"
        role="status"
        class="fixed bottom-6 right-6 z-50 flex items-center gap-2 rounded-xl px-4 py-3 text-sm font-medium text-white shadow-xl"
        :class="toast.kind === 'ok' ? 'bg-emerald-600' : 'bg-rose-600'"
      >
        <AppIcon :name="toast.kind === 'ok' ? 'check' : 'alert'" :size="18" /> {{ toast.text }}
      </div>
    </Transition>
  </div>
</template>
