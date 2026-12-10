<!-- Trang Cảnh báo: danh sách, lọc, đánh dấu đã xem. -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { ALERT_LABEL } from '@/constants/iot'
import { useToastStore } from '@/stores/toast'
import type { AlertType, PostureAlert } from '@/types/iot'
import { fmtDateTime, fmtDuration, timeAgo } from '@/utils/format'

const { data, loading } = useAsync(iotApi.alerts)
const toast = useToastStore()
// Bộ lọc danh sách.
type Filter = 'all' | 'unread' | AlertType
const filter = ref<Filter>('all')
const acked = ref(new Set<string>())

// Cảnh báo đã xem chưa.
const isAcked = (a: PostureAlert) => a.acknowledged || acked.value.has(a.id)
const list = computed(() =>
  (data.value ?? []).filter((a) => (filter.value === 'all' ? true : filter.value === 'unread' ? !isAcked(a) : a.type === filter.value)),
)
const unread = computed(() => (data.value ?? []).filter((a) => !isAcked(a)).length)
const ICON: Record<AlertType, string> = {
  bad_posture: 'alert',
  long_sitting: 'clock',
  too_close: 'ruler',
  poor_environment: 'sun',
  slumped: 'alert',
  drowsy: 'clock',
  device_offline: 'wifiOff',
}
// Đánh dấu đã xem một cảnh báo.
async function ack(a: PostureAlert): Promise<void> {
  acked.value = new Set([...acked.value, a.id])
  try {
    await iotApi.ackAlert(a.id)
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
// Đánh dấu đã xem tất cả.
async function ackAll(): Promise<void> {
  acked.value = new Set((data.value ?? []).map((a) => a.id))
  try {
    await iotApi.ackAllAlerts()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Thông báo" title="Cảnh báo" :description="`${unread} cảnh báo chưa xem. Cảnh báo được ghi lại lúc bắt đầu, theo ngưỡng trong Cài đặt giám sát.`">
      <template #actions>
        <button class="btn-secondary" :disabled="unread === 0" @click="ackAll"><AppIcon name="check" :size="16" /> Đánh dấu đã xem tất cả</button>
      </template>
    </PageHeader>

    <SegmentedControl
      v-model="filter"
      label="Lọc cảnh báo"
      :options="[
        { value: 'all', label: 'Tất cả' },
        { value: 'unread', label: 'Chưa xem' },
        { value: 'bad_posture', label: 'Sai tư thế' },
        { value: 'long_sitting', label: 'Ngồi lâu' },
        { value: 'too_close', label: 'Quá gần' },
        { value: 'poor_environment', label: 'Môi trường' },
        { value: 'slumped', label: 'Gục bàn' },
        { value: 'drowsy', label: 'Buồn ngủ' },
      ]"
    />

    <div class="overflow-hidden rounded-md border border-line bg-surface">
      <div v-if="loading" class="p-8"><SkeletonBlock :lines="6" height="1.25rem" /></div>
      <EmptyState v-else-if="list.length === 0" icon="bell" title="Không có cảnh báo" description="Không có cảnh báo nào khớp với bộ lọc này." />
      <ul v-else class="divide-y divide-line">
        <li v-for="a in list" :key="a.id" class="flex items-center gap-5 px-8 py-5" :class="isAcked(a) ? '' : 'bg-subtle/50'">
          <span
            class="grid size-9 shrink-0 place-items-center rounded-md border"
            :class="a.type === 'device_offline' || a.type === 'poor_environment' || a.type === 'drowsy' ? 'border-line text-ink' : 'border-alert/30 text-alert'"
          >
            <AppIcon :name="ICON[a.type]" :size="18" />
          </span>
          <div class="min-w-0 flex-1">
            <p class="flex items-center gap-2 text-sm font-medium text-ink">
              {{ ALERT_LABEL[a.type] }}
              <span v-if="!isAcked(a)" class="size-1.5 rounded-md bg-alert" aria-label="Chưa xem" />
            </p>
            <p class="mt-0.5 text-[13px] text-muted">
              {{ a.message }} · kéo dài {{ fmtDuration(a.duration_seconds) }}<span v-if="a.sos_sent" class="font-medium text-alert"> · đã gửi thông báo khẩn cấp</span>
            </p>
          </div>
          <div class="hidden text-right text-xs text-muted sm:block">
            <p>{{ timeAgo(a.ts) }}</p>
            <p class="num">{{ fmtDateTime(a.ts) }}</p>
          </div>
          <button v-if="!isAcked(a)" class="btn-ghost shrink-0" @click="ack(a)">Đã xem</button>
        </li>
      </ul>
    </div>
  </div>
</template>
