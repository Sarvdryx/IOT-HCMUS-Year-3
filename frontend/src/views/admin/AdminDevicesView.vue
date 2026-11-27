<script setup lang="ts">
import { computed, ref } from 'vue'
import { iotApi } from '@/api/iot'
import WifiSetup from '@/components/iot/WifiSetup.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { timeAgo } from '@/utils/format'

const { data, loading, run } = useAsync(iotApi.allDevices)
const q = ref('')
const list = computed(() => {
  const s = q.value.trim().toLowerCase()
  return (data.value ?? []).filter((d) => !s || [d.id, d.name, d.owner_username, d.ip ?? ''].some((v) => v.toLowerCase().includes(s)))
})
const LATEST_FW = 'posture-fw 0.3.1'
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Quản trị" title="Thiết bị" description="Mọi ESP32-CAM đã ghép nối trong hệ thống.">
      <template #actions>
        <button class="btn-secondary" :disabled="loading" @click="run"><AppIcon name="refresh" :size="16" /> Làm mới</button>
      </template>
    </PageHeader>

    <WifiSetup />
    <div class="overflow-hidden rounded-md border border-line bg-surface">
      <div class="flex flex-wrap items-center gap-4 border-b border-line p-6">
        <div class="relative w-full max-w-sm">
          <AppIcon name="search" :size="18" class="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-muted" />
          <input v-model="q" type="search" placeholder="Tìm theo mã, tên, chủ sở hữu, IP…" class="input pl-10" />
        </div>
        <p class="ml-auto text-sm text-muted">{{ list.length }} thiết bị</p>
      </div>
      <div v-if="loading && !data" class="p-8"><SkeletonBlock :lines="5" /></div>
      <EmptyState v-else-if="list.length === 0" icon="cpu" title="Không tìm thấy thiết bị" />
      <div v-else class="overflow-x-auto">
        <table class="table min-w-[860px]">
          <thead>
            <tr><th>Thiết bị</th><th>Chủ sở hữu</th><th>Trạng thái</th><th>LED</th><th>Firmware</th><th class="text-right">Wi-Fi</th><th class="text-right">Lần cuối</th></tr>
          </thead>
          <tbody>
            <tr v-for="d in list" :key="d.id">
              <td><p class="font-medium text-ink">{{ d.name }}</p><p class="num text-xs text-muted">{{ d.id }} · {{ d.ip ?? 'không có IP' }}</p></td>
              <td class="text-ink">@{{ d.owner_username }}</td>
              <td><StatusBadge :kind="d.status" /></td>
              <td><LedIndicator :color="d.led" :show-label="false" /></td>
              <td>
                <span class="text-ink">{{ d.firmware }}</span>
                <span v-if="d.firmware !== LATEST_FW" class="ml-2 rounded-md border border-alert/30 px-1.5 py-0.5 text-[11px] text-alert">Cũ</span>
              </td>
              <td class="num text-right">{{ d.rssi_dbm === null ? '—' : `${d.rssi_dbm} dBm` }}</td>
              <td class="text-right text-muted">{{ timeAgo(d.last_seen) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <p class="text-xs text-muted">Dữ liệu mô phỏng — sẽ nối với bảng <code>devices</code> ở bước tiếp theo.</p>
  </div>
</template>
