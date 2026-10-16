<script setup lang="ts">
import { computed } from 'vue'
import { adminApi } from '@/api/admin'
import { iotApi } from '@/api/iot'
import ColumnChart from '@/components/charts/ColumnChart.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatTile from '@/components/ui/StatTile.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { timeAgo } from '@/utils/format'

const users = useAsync(adminApi.stats) // real API
const overview = useAsync(iotApi.overview) // mock
const devices = useAsync(iotApi.allDevices) // mock

const o = computed(() => overview.data.value)
const hourLabels = computed(() => o.value?.readings_per_hour.map((p) => `${p.hour}h`) ?? [])
const hourValues = computed(() => ({ v: o.value?.readings_per_hour.map((p) => p.value) ?? [] }))
const offline = computed(() => devices.data.value?.filter((d) => d.status === 'offline') ?? [])
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Quản trị" title="Tổng quan hệ thống" description="Người dùng, thiết bị và lưu lượng dữ liệu của toàn hệ thống." />

    <section class="bento grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
      <StatTile label="Người dùng" :value="users.data.value?.total_users ?? null" :caption="users.data.value ? `${users.data.value.active_users} đang hoạt động · ${users.data.value.admins} admin` : undefined" />
      <StatTile
        label="Thiết bị trực tuyến"
        :value="o ? `${o.devices_online}/${o.devices_total}` : null"
        :tone="o ? (o.devices_online === o.devices_total ? 'safe' : 'alert') : 'neutral'"
      />
      <StatTile label="Bản ghi 24 giờ" :value="o ? o.readings_24h.toLocaleString('vi-VN') : null" :caption="o ? `${o.alerts_24h} cảnh báo được tạo` : undefined" />
      <StatTile label="Độ trễ suy luận AI" :value="o?.avg_latency_ms ?? null" unit="ms" caption="Trung bình mỗi khung hình" />
    </section>

    <section class="bento grid-cols-1 xl:grid-cols-[2fr_1fr]">
      <BentoCell eyebrow="24 giờ qua" title="Số bản ghi tư thế mỗi giờ">
        <SkeletonBlock v-if="!o" height="220px" />
        <ColumnChart v-else :labels="hourLabels" :series="[{ key: 'v', label: 'Bản ghi', color: 'var(--color-ink)' }]" :values="hourValues" aria-label="Số bản ghi mỗi giờ" />
      </BentoCell>

      <BentoCell eyebrow="Cần chú ý" title="Thiết bị mất kết nối" flush>
        <ul v-if="devices.data.value" class="divide-y divide-line border-t border-line">
          <li v-for="d in offline" :key="d.id" class="flex items-center justify-between gap-4 px-8 py-4">
            <div class="min-w-0">
              <p class="truncate text-sm font-medium text-ink">{{ d.name }}</p>
              <p class="text-xs text-muted">@{{ d.owner_username }} · {{ timeAgo(d.last_seen) }}</p>
            </div>
            <StatusBadge kind="offline" />
          </li>
          <li v-if="offline.length === 0" class="px-8 py-6 text-sm text-muted">Tất cả thiết bị đang trực tuyến.</li>
        </ul>
        <div v-else class="px-8 pb-8"><SkeletonBlock :lines="3" /></div>
        <div class="mt-auto border-t border-line px-8 py-5"><RouterLink :to="{ name: 'admin-devices' }" class="text-[13px] font-medium underline underline-offset-4">Xem tất cả thiết bị</RouterLink></div>
      </BentoCell>
    </section>

    <p class="text-xs text-muted">Số liệu người dùng lấy từ API thật. Số liệu thiết bị, bản ghi và AI hiện là dữ liệu mô phỏng.</p>
  </div>
</template>
