<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { adminApi } from '@/api/admin'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatTile from '@/components/ui/StatTile.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import type { AdminStats, User, UserAdminUpdate, UserRole } from '@/types/auth'
import { fmtDate } from '@/utils/format'

const auth = useAuthStore()
const toast = useToastStore()

const stats = ref<AdminStats | null>(null)
const users = ref<User[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const search = ref('')
const loading = ref(false)
const savingId = ref<string | null>(null)
const rev = ref(0)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

async function loadStats(): Promise<void> {
  try {
    stats.value = await adminApi.stats()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

async function loadUsers(): Promise<void> {
  loading.value = true
  try {
    const res = await adminApi.listUsers({ skip: (page.value - 1) * pageSize, limit: pageSize, search: search.value.trim() || undefined })
    users.value = res.items
    total.value = res.total
  } catch (err) {
    toast.error(getErrorMessage(err))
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
    toast.success(`Đã cập nhật @${updated.username}`)
    void loadStats()
  } catch (err) {
    toast.error(getErrorMessage(err))
    rev.value++ // force rows to re-render so the <select>/switch snap back to the server state
  } finally {
    savingId.value = null
  }
}

function onRoleChange(u: User, e: Event): void {
  const role = (e.target as HTMLSelectElement).value as UserRole
  if (role !== u.role) void update(u, { role })
}

const isSelf = (u: User): boolean => u.uuid === auth.user?.uuid

onMounted(() => {
  void loadStats()
  void loadUsers()
})
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Quản trị" title="Người dùng" description="Phân quyền và khóa / mở tài khoản. Hạ quyền hoặc khóa có hiệu lực ngay lập tức." />

    <section class="bento grid-cols-1 sm:grid-cols-3">
      <StatTile label="Tổng người dùng" :value="stats?.total_users ?? null" />
      <StatTile label="Đang hoạt động" :value="stats?.active_users ?? null" tone="safe" />
      <StatTile label="Quản trị viên" :value="stats?.admins ?? null" />
    </section>

    <div class="overflow-hidden rounded-md border border-line bg-surface">
      <div class="flex flex-wrap items-center gap-4 border-b border-line p-6">
        <div class="relative w-full max-w-sm">
          <AppIcon name="search" :size="18" class="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-muted" />
          <input v-model="search" type="search" placeholder="Tìm theo email, username, họ tên…" class="input pl-10" />
        </div>
        <p class="num ml-auto text-sm text-muted">{{ total }} người dùng</p>
      </div>

      <EmptyState v-if="!loading && users.length === 0" icon="users" title="Không tìm thấy người dùng" description="Thử từ khóa khác." />
      <div v-else class="overflow-x-auto">
        <table class="table min-w-[760px]" :class="{ 'opacity-60': loading }">
          <thead>
            <tr><th>Người dùng</th><th>Vai trò</th><th>Trạng thái</th><th>Hoạt động</th><th class="text-right">Ngày tạo</th></tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="`${u.uuid}-${rev}`">
              <td>
                <div class="flex items-center gap-3">
                  <div class="grid size-9 shrink-0 place-items-center rounded-md border border-line text-sm font-semibold">{{ u.username.slice(0, 1).toUpperCase() }}</div>
                  <div class="min-w-0">
                    <p class="truncate font-medium text-ink">
                      {{ u.full_name || u.username }}
                      <span v-if="isSelf(u)" class="ml-1 rounded-md border border-line px-1.5 py-0.5 text-[10px] font-semibold tracking-[0.08em] text-muted uppercase">Bạn</span>
                    </p>
                    <p class="truncate text-xs text-muted">@{{ u.username }} · {{ u.email }}</p>
                  </div>
                </div>
              </td>
              <td>
                <select
                  :value="u.role"
                  :disabled="isSelf(u) || savingId === u.uuid"
                  class="input h-9 w-28 text-sm disabled:cursor-not-allowed disabled:opacity-60"
                  :aria-label="`Vai trò của ${u.username}`"
                  @change="onRoleChange(u, $event)"
                >
                  <option value="user">User</option>
                  <option value="admin">Admin</option>
                </select>
              </td>
              <td><StatusBadge :kind="u.is_active ? 'active' : 'disabled'" /></td>
              <td>
                <ToggleSwitch
                  :model-value="u.is_active"
                  :label="u.is_active ? `Khóa ${u.username}` : `Mở khóa ${u.username}`"
                  :disabled="isSelf(u) || savingId === u.uuid"
                  @update:model-value="(v: boolean) => update(u, { is_active: v })"
                />
              </td>
              <td class="num text-right text-muted">{{ fmtDate(u.created_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex items-center justify-between border-t border-line px-6 py-4 text-sm">
        <span class="num text-muted">Trang {{ page }} / {{ totalPages }}</span>
        <div class="flex gap-2">
          <button class="btn-secondary h-9 px-3" :disabled="page <= 1" @click="page--"><AppIcon name="chevronLeft" :size="16" /> Trước</button>
          <button class="btn-secondary h-9 px-3" :disabled="page >= totalPages" @click="page++">Sau <AppIcon name="chevronRight" :size="16" /></button>
        </div>
      </div>
    </div>
  </div>
</template>
