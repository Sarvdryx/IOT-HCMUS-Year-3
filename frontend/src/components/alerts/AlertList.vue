<!-- Cảnh báo trên trang Lịch sử: xem theo từng ngày (lịch, tới lui), lọc, đánh dấu đã xem, bật tắt thông báo cảnh báo mới, ẩn hiện cả mục. -->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import DatePicker from '@/components/ui/DatePicker.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import SelectMenu from '@/components/ui/SelectMenu.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { ALERT_LABEL } from '@/constants/iot'
import { useAlertFeedStore } from '@/stores/alertFeed'
import { useToastStore } from '@/stores/toast'
import type { AlertDay, AlertType, PostureAlert } from '@/types/iot'
import { addDays, fmtDayShort, fmtDuration, timeAgo, toYmd } from '@/utils/format'

// Ngày đang chọn trên lịch của trang Lịch sử, mục cảnh báo đi theo ngày này.
const props = defineProps<{ day?: string | null }>()
const toast = useToastStore()
const feed = useAlertFeedStore()

const OPEN_KEY = 'postureai.alerts.open'
const today = toYmd(new Date())
// Mục cảnh báo đang hiện hay ẩn, trình duyệt nhớ lựa chọn.
const open = ref(localStorage.getItem(OPEN_KEY) !== '0')
watch(open, (v) => localStorage.setItem(OPEN_KEY, v ? '1' : '0'))
// Ngày đang xem.
const day = ref(props.day ?? today)
const alerts = ref<PostureAlert[] | null>(null)
const days = ref<AlertDay[]>([])
const failed = ref(false)

// Bộ lọc danh sách.
const filter = ref<'all' | 'unread'>('all')
const type = ref<AlertType | ''>('')
const acked = ref(new Set<string>())

// Số cảnh báo theo ngày trong một năm gần nhất, để đánh dấu trên lịch.
async function loadDays(): Promise<void> {
  try {
    days.value = await iotApi.alertDays(addDays(today, -365), today)
  } catch {
    days.value = []
  }
}
// Cảnh báo của ngày đang xem.
async function loadDay(silent = false): Promise<void> {
  if (!silent) alerts.value = null
  failed.value = false
  try {
    alerts.value = await iotApi.alerts(day.value)
  } catch {
    failed.value = true
    alerts.value = []
  }
}

onMounted(async () => {
  await loadDays()
  const last = days.value[days.value.length - 1]?.date
  if (!props.day && last && !days.value.some((d) => d.date === today)) day.value = last
  await loadDay()
})
watch(() => props.day, (d) => { if (d) day.value = d })
watch(day, () => {
  acked.value = new Set()
  void loadDay()
})
watch(
  () => feed.tick,
  () => {
    void loadDays()
    if (day.value === today) void loadDay(true)
  },
)

const marks = computed(() => Object.fromEntries(days.value.map((d) => [d.date, { count: d.count, unread: d.unread }])))
const isAcked = (a: PostureAlert) => a.acknowledged || acked.value.has(a.id)
const list = computed(() =>
  (alerts.value ?? []).filter((a) => (filter.value === 'all' || !isAcked(a)) && (!type.value || a.type === type.value)),
)
const total = computed(() => alerts.value?.length ?? 0)
const unread = computed(() => (alerts.value ?? []).filter((a) => !isAcked(a)).length)
// Ngày có cảnh báo gần nhất trước ngày đang xem.
const prevAlertDay = computed(() => [...days.value].reverse().find((d) => d.date < day.value)?.date)

const ICON: Record<AlertType, string> = {
  bad_posture: 'alert',
  too_close: 'ruler',
  poor_environment: 'sun',
  slumped: 'alert',
  drowsy: 'clock',
  device_offline: 'wifiOff',
}
// Các lựa chọn lọc theo loại, kèm số cảnh báo của từng loại trong ngày.
const typeOptions = computed(() => {
  const all = alerts.value ?? []
  return [
    { value: '' as AlertType | '', label: 'Mọi loại', icon: 'bell', count: all.length },
    ...(Object.keys(ALERT_LABEL) as AlertType[]).map((k) => ({
      value: k as AlertType | '',
      label: ALERT_LABEL[k],
      icon: ICON[k],
      count: all.filter((a) => a.type === k).length,
    })),
  ]
})
// Lấy giờ phút của một mốc thời gian.
const clock = (iso: string) => new Date(iso).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })

// Giảm số chưa xem của ngày đang xem trên lịch.
function dropUnread(n: number | 'all'): void {
  days.value = days.value.map((d) => (n === 'all' || d.date === day.value ? { ...d, unread: n === 'all' ? 0 : Math.max(0, d.unread - n) } : d))
}
// Đánh dấu đã xem một cảnh báo.
async function ack(a: PostureAlert): Promise<void> {
  acked.value = new Set([...acked.value, a.id])
  dropUnread(1)
  feed.markRead(1)
  try {
    await iotApi.ackAlert(a.id)
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
// Đánh dấu đã xem mọi cảnh báo, của mọi ngày.
async function ackAll(): Promise<void> {
  acked.value = new Set((alerts.value ?? []).map((a) => a.id))
  dropUnread('all')
  feed.markRead('all')
  try {
    await iotApi.ackAllAlerts()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
</script>

<template>
  <section class="space-y-6" aria-labelledby="alerts-title">
    <div class="flex flex-wrap items-end justify-between gap-4 border-t border-line pt-10">
      <div>
        <p class="eyebrow">Cảnh báo</p>
        <h2 id="alerts-title" class="mt-1 text-xl font-semibold tracking-tight text-ink">
          {{ total }} cảnh báo<span v-if="unread" class="text-muted"> · {{ unread }} chưa xem</span>
        </h2>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <template v-if="open">
          <button class="grid size-9 place-items-center rounded-md border border-line bg-surface text-ink hover:bg-subtle" aria-label="Ngày trước" @click="day = addDays(day, -1)">
            <AppIcon name="chevronLeft" :size="16" />
          </button>
          <DatePicker v-model="day" :max="today" :marks="marks" label="Ngày xem cảnh báo" />
          <button
            class="grid size-9 place-items-center rounded-md border border-line bg-surface text-ink hover:bg-subtle disabled:pointer-events-none disabled:opacity-40"
            aria-label="Ngày sau"
            :disabled="day >= today"
            @click="day = addDays(day, 1)"
          >
            <AppIcon name="chevronRight" :size="16" />
          </button>
        </template>
        <button
          class="ml-1 grid size-9 place-items-center rounded-md border transition-colors"
          :class="feed.muted ? 'border-line bg-subtle text-muted hover:text-ink' : 'border-line bg-surface text-ink hover:bg-subtle'"
          :aria-pressed="!feed.muted"
          :aria-label="feed.muted ? 'Bật thông báo cảnh báo mới' : 'Tắt thông báo cảnh báo mới'"
          :title="feed.muted ? 'Thông báo đang tắt. Bấm để bật' : 'Thông báo đang bật. Bấm để tắt'"
          @click="feed.toggleMute()"
        >
          <AppIcon :name="feed.muted ? 'bellOff' : 'bell'" :size="16" />
        </button>
        <label class="ml-3 flex items-center gap-2 border-l border-line pl-4 text-[13px] text-muted">
          Hiện chi tiết
          <ToggleSwitch v-model="open" label="Hiện chi tiết cảnh báo" />
        </label>
      </div>
    </div>

    <p v-if="!open" class="text-sm text-muted">Danh sách cảnh báo đang ẩn. Bật công tắc để xem theo ngày, lọc và đánh dấu đã xem</p>

    <template v-else>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-3">
          <SegmentedControl
            v-model="filter"
            label="Lọc theo trạng thái"
            :options="[
              { value: 'all', label: 'Tất cả' },
              { value: 'unread', label: 'Chưa xem' },
            ]"
          />
          <SelectMenu v-model="type" label="Lọc theo loại cảnh báo" :options="typeOptions" />
        </div>
        <button class="btn-ghost" :disabled="!feed.unread && !unread" @click="ackAll"><AppIcon name="check" :size="16" /> Đã xem tất cả</button>
      </div>

      <div class="overflow-hidden rounded-md border border-line bg-surface">
        <div v-if="!alerts" class="p-8"><SkeletonBlock :lines="6" height="1.25rem" /></div>
        <p v-else-if="failed" class="p-8 text-sm text-alert">Không tải được cảnh báo của ngày này. Thử tải lại trang</p>
        <EmptyState v-else-if="total === 0" icon="bell" title="Không có cảnh báo" description="Ngày này không ghi nhận cảnh báo nào">
          <button v-if="prevAlertDay" class="btn-secondary h-9 text-[13px]" @click="day = prevAlertDay">
            Xem ngày gần nhất có cảnh báo ({{ fmtDayShort(prevAlertDay) }})
          </button>
        </EmptyState>
        <EmptyState v-else-if="list.length === 0" icon="bell" title="Không có cảnh báo" description="Không có cảnh báo nào khớp với bộ lọc này" />
        <ul v-else class="max-h-[36rem] divide-y divide-line overflow-y-auto">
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
              <p class="num text-[13px] font-medium text-ink">{{ clock(a.ts) }}</p>
              <p>{{ timeAgo(a.ts) }}</p>
            </div>
            <button v-if="!isAcked(a)" class="btn-ghost shrink-0" @click="ack(a)">Đã xem</button>
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>
