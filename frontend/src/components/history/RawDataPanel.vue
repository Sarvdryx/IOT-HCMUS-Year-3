<!-- Bảng dữ liệu gốc từ thiết bị ở cuối trang Lịch sử: bản ghi 5 giây, cảnh báo, phiên Pomodoro của một ngày, mặc định ẩn. -->
<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import DatePicker from '@/components/ui/DatePicker.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { ALERT_LABEL } from '@/constants/iot'
import type { AiStatus, AlertRow, AlertType, FocusSession, ReadingPage } from '@/types/iot'
import { toYmd } from '@/utils/format'

const props = defineProps<{ day: string | null }>()

type Tab = 'readings' | 'alerts' | 'focus'
type StatusFilter = 'all' | AiStatus

const OPEN_KEY = 'postureai.rawdata.open'
const PAGE_SIZE = 100
const TABS: { value: Tab; label: string }[] = [
  { value: 'readings', label: 'Bản ghi tư thế' },
  { value: 'alerts', label: 'Cảnh báo' },
  { value: 'focus', label: 'Phiên Pomodoro' },
]
const STATUS_TEXT: Record<AiStatus, string> = {
  good: 'Đúng',
  bad: 'Sai',
  slumped: 'Gục',
  no_person: 'Không có người',
  unknown: 'Chưa rõ',
}
const STATUS_CLS: Record<AiStatus, string> = {
  good: 'text-safe',
  bad: 'text-alert',
  slumped: 'text-alert',
  no_person: 'text-muted',
  unknown: 'text-muted',
}

const today = toYmd(new Date())
const open = ref(localStorage.getItem(OPEN_KEY) === '1')
const date = ref(props.day ?? today)
const tab = ref<Tab>('readings')
const status = ref<StatusFilter>('all')
const page = ref(0)
const loading = ref(false)
const error = ref('')
const readings = ref<ReadingPage | null>(null)
const alerts = ref<AlertRow[] | null>(null)
const focus = ref<FocusSession[] | null>(null)
const scroller = ref<HTMLElement | null>(null)
const cache = new Map<string, ReadingPage | AlertRow[] | FocusSession[]>()
let seq = 0

watch(open, (v) => localStorage.setItem(OPEN_KEY, v ? '1' : '0'))
watch(() => props.day, (d) => { if (d) date.value = d })

const pages = computed(() => Math.max(1, Math.ceil((readings.value?.total ?? 0) / PAGE_SIZE)))
const statusOptions = computed(() => {
  const counts = readings.value?.by_status ?? {}
  const all = Object.values(counts).reduce((s, n) => s + (n ?? 0), 0)
  return [
    { value: 'all' as StatusFilter, label: `Tất cả ${all}` },
    ...(Object.keys(STATUS_TEXT) as AiStatus[])
      .filter((k) => counts[k])
      .map((k) => ({ value: k as StatusFilter, label: `${STATUS_TEXT[k]} ${counts[k]}` })),
  ]
})
const current = computed(() => (tab.value === 'readings' ? readings.value : tab.value === 'alerts' ? alerts.value : focus.value))
const rowCount = computed(() => {
  if (tab.value === 'readings') return readings.value?.items.length ?? 0
  return (tab.value === 'alerts' ? alerts.value : focus.value)?.length ?? 0
})

// Khóa bộ nhớ đệm của tab, ngày, bộ lọc và trang đang xem.
function cacheKey(): string {
  return tab.value === 'readings' ? `readings|${date.value}|${status.value}|${page.value}` : `${tab.value}|${date.value}`
}

// Đặt dữ liệu vào đúng tab.
function show(key: string, data: ReadingPage | AlertRow[] | FocusSession[]): void {
  if (key.startsWith('readings')) readings.value = data as ReadingPage
  else if (key.startsWith('alerts')) alerts.value = data as AlertRow[]
  else focus.value = data as FocusSession[]
}

// Hiện ngay dữ liệu đã có trong bộ nhớ đệm rồi tải bản mới, bỏ kết quả của lần tải cũ hơn.
async function load(): Promise<void> {
  if (!open.value) return
  const key = cacheKey()
  const id = ++seq
  error.value = ''
  const hit = cache.get(key)
  if (hit) show(key, hit)
  loading.value = true
  try {
    const filter = status.value === 'all' ? undefined : status.value
    const data = tab.value === 'readings'
      ? await iotApi.rawReadings(date.value, page.value * PAGE_SIZE, PAGE_SIZE, filter)
      : tab.value === 'alerts'
        ? await iotApi.rawAlerts(date.value)
        : (await iotApi.focusSessions(date.value)).sessions
    if (id !== seq) return
    cache.set(key, data)
    show(key, data)
  } catch (err) {
    if (id === seq) error.value = getErrorMessage(err)
  } finally {
    if (id === seq) loading.value = false
  }
}

// Đưa bảng về dòng đầu khi đổi sang dữ liệu khác.
function toTop(): void {
  void nextTick(() => scroller.value?.scrollTo({ top: 0 }))
}
watch([date, status], () => {
  if (page.value !== 0) page.value = 0
  else void load()
  toTop()
})
watch(tab, () => {
  void load()
  toTop()
})
watch(page, () => {
  void load()
  toTop()
})
watch(open, () => void load(), { immediate: true })

// Tải toàn bộ bản ghi tư thế của ngày về máy dạng CSV.
async function downloadCsv(): Promise<void> {
  try {
    const blob = await iotApi.rawReadingsCsv(date.value)
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `readings-${date.value}.csv`
    a.click()
    URL.revokeObjectURL(a.href)
  } catch (err) {
    error.value = getErrorMessage(err)
  }
}

// Giờ phút giây theo giờ Việt Nam.
const hms = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString('vi-VN', { hour12: false }) : '—')
// Số có số chữ số thập phân cho trước, trống thì là gạch ngang.
const num = (v: number | null, digits = 1) => (v === null ? '—' : v.toFixed(digits))
// Tên tiếng Việt của loại cảnh báo.
const alertName = (t: string) => ALERT_LABEL[t as AlertType] ?? t
</script>

<template>
  <InsightCard title="Dữ liệu gốc từ thiết bị" :meta="open ? date : 'Đang ẩn'">
    <template #actions>
      <span class="text-[13px] text-muted">Hiện dữ liệu</span>
      <ToggleSwitch v-model="open" label="Hiện dữ liệu gốc từ thiết bị" />
    </template>

    <p v-if="!open" class="text-sm text-muted">
      Bảng từng bản ghi 5 giây, cảnh báo và phiên Pomodoro đúng như lưu trong cơ sở dữ liệu. Bật công tắc để xem
    </p>

    <template v-else>
      <div class="flex flex-wrap items-center gap-3">
        <DatePicker v-model="date" :max="today" label="Ngày xem dữ liệu gốc" />
        <SegmentedControl v-model="tab" label="Loại dữ liệu" :options="TABS" />
        <button class="btn-secondary ml-auto" :class="tab === 'readings' ? '' : 'invisible'" :disabled="!readings?.total" @click="downloadCsv">
          <AppIcon name="file" :size="16" /> Tải CSV cả ngày
        </button>
      </div>

      <div class="mt-4 flex h-9 items-center overflow-x-auto">
        <SegmentedControl v-if="tab === 'readings'" v-model="status" label="Lọc theo trạng thái" :options="statusOptions" />
        <p v-else class="num text-[13px] text-muted">{{ rowCount }} {{ tab === 'alerts' ? 'cảnh báo' : 'phiên' }} trong ngày</p>
      </div>

      <div
        ref="scroller"
        class="relative mt-4 h-[480px] overflow-auto overscroll-contain rounded-md border border-line [scrollbar-gutter:stable]"
        :aria-busy="loading"
      >
        <div v-if="error" class="grid h-full place-items-center px-8 text-sm text-alert">{{ error }}</div>
        <div v-else-if="!current" class="grid h-full place-items-center text-sm text-muted">Đang tải…</div>
        <div v-else-if="!rowCount && !loading" class="grid h-full place-items-center text-sm text-muted">
          {{ tab === 'readings' ? 'Không có bản ghi tư thế' : tab === 'alerts' ? 'Không có cảnh báo' : 'Không có phiên Pomodoro' }} trong ngày này
        </div>

        <table v-else-if="tab === 'readings' && readings" class="w-full min-w-[880px] text-left text-[13px] transition-opacity" :class="loading ? 'opacity-60' : ''">
          <thead class="sticky top-0 z-10 bg-subtle text-xs text-muted">
            <tr>
              <th class="px-3 py-2 font-medium">Thời gian</th>
              <th class="px-3 py-2 font-medium">Trạng thái</th>
              <th class="px-3 py-2 text-right font-medium">Góc cổ (°)</th>
              <th class="px-3 py-2 text-right font-medium">Mũi so với vai</th>
              <th class="px-3 py-2 text-right font-medium">Lệch vai (°)</th>
              <th class="px-3 py-2 text-right font-medium">Khoảng cách (cm)</th>
              <th class="px-3 py-2 text-right font-medium">Độ sáng</th>
              <th class="px-3 py-2 text-right font-medium">Tin cậy</th>
              <th class="px-3 py-2 font-medium">LED</th>
              <th class="px-3 py-2 font-medium">Thiết bị</th>
            </tr>
          </thead>
          <tbody class="num divide-y divide-line">
            <tr v-for="r in readings.items" :key="r.ts">
              <td class="px-3 py-1.5 text-ink">{{ hms(r.ts) }}</td>
              <td class="px-3 py-1.5 font-medium" :class="STATUS_CLS[r.status]">{{ STATUS_TEXT[r.status] ?? r.status }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.neck_angle_deg) }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.nose_rel, 3) }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.shoulder_tilt_deg) }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.distance_cm, 0) }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.brightness, 0) }}</td>
              <td class="px-3 py-1.5 text-right">{{ num(r.confidence, 2) }}</td>
              <td class="px-3 py-1.5">{{ r.led }}</td>
              <td class="truncate px-3 py-1.5 text-muted">{{ r.device }}</td>
            </tr>
          </tbody>
        </table>

        <table v-else-if="tab === 'alerts' && alerts" class="w-full min-w-[720px] text-left text-[13px] transition-opacity" :class="loading ? 'opacity-60' : ''">
          <thead class="sticky top-0 z-10 bg-subtle text-xs text-muted">
            <tr>
              <th class="px-3 py-2 font-medium">Bắt đầu</th>
              <th class="px-3 py-2 font-medium">Kết thúc</th>
              <th class="px-3 py-2 text-right font-medium">Thời lượng (giây)</th>
              <th class="px-3 py-2 font-medium">Loại</th>
              <th class="px-3 py-2 font-medium">Đã xem</th>
              <th class="px-3 py-2 font-medium">SOS</th>
              <th class="px-3 py-2 font-medium">Thiết bị</th>
            </tr>
          </thead>
          <tbody class="num divide-y divide-line">
            <tr v-for="a in alerts" :key="a.started_at + a.type">
              <td class="px-3 py-1.5 text-ink">{{ hms(a.started_at) }}</td>
              <td class="px-3 py-1.5">{{ a.ended_at ? hms(a.ended_at) : 'Đang diễn ra' }}</td>
              <td class="px-3 py-1.5 text-right">{{ a.duration_s ?? '—' }}</td>
              <td class="px-3 py-1.5 text-ink">{{ alertName(a.type) }}</td>
              <td class="px-3 py-1.5">{{ a.acknowledged ? 'Có' : 'Chưa' }}</td>
              <td class="px-3 py-1.5" :class="a.sos_sent ? 'font-medium text-alert' : ''">{{ a.sos_sent ? 'Đã gửi' : '—' }}</td>
              <td class="truncate px-3 py-1.5 text-muted">{{ a.device }}</td>
            </tr>
          </tbody>
        </table>

        <table v-else-if="tab === 'focus' && focus" class="w-full min-w-[720px] text-left text-[13px] transition-opacity" :class="loading ? 'opacity-60' : ''">
          <thead class="sticky top-0 z-10 bg-subtle text-xs text-muted">
            <tr>
              <th class="px-3 py-2 font-medium">Bắt đầu</th>
              <th class="px-3 py-2 font-medium">Kết thúc</th>
              <th class="px-3 py-2 text-right font-medium">Đặt (phút)</th>
              <th class="px-3 py-2 text-right font-medium">Thực tế (phút)</th>
              <th class="px-3 py-2 font-medium">Hoàn thành</th>
              <th class="px-3 py-2 text-right font-medium">Phút đúng</th>
              <th class="px-3 py-2 text-right font-medium">Phút sai</th>
              <th class="px-3 py-2 text-right font-medium">Điểm</th>
            </tr>
          </thead>
          <tbody class="num divide-y divide-line">
            <tr v-for="s in focus" :key="s.started_at">
              <td class="px-3 py-1.5 text-ink">{{ hms(s.started_at) }}</td>
              <td class="px-3 py-1.5">{{ hms(s.ended_at) }}</td>
              <td class="px-3 py-1.5 text-right">{{ s.planned_min }}</td>
              <td class="px-3 py-1.5 text-right">{{ s.actual_min }}</td>
              <td class="px-3 py-1.5" :class="s.completed ? 'text-safe' : 'text-muted'">{{ s.completed ? 'Có' : 'Dừng sớm' }}</td>
              <td class="px-3 py-1.5 text-right">{{ s.good_minutes }}</td>
              <td class="px-3 py-1.5 text-right">{{ s.bad_minutes }}</td>
              <td class="px-3 py-1.5 text-right text-ink">{{ s.score ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="mt-4 flex h-8 items-center justify-between gap-4 text-[13px] text-muted">
        <span class="num">
          <template v-if="tab === 'readings' && readings?.total">
            Dòng {{ page * PAGE_SIZE + 1 }} đến {{ Math.min((page + 1) * PAGE_SIZE, readings.total) }} trên {{ readings.total }}
          </template>
          <template v-else-if="loading">Đang tải…</template>
        </span>
        <div v-if="tab === 'readings'" class="flex items-center gap-2">
          <button class="btn-ghost h-8" :disabled="page === 0 || loading" @click="page--">Trang trước</button>
          <span class="num w-12 text-center">{{ page + 1 }}/{{ pages }}</span>
          <button class="btn-ghost h-8" :disabled="page + 1 >= pages || loading" @click="page++">Trang sau</button>
        </div>
      </div>
    </template>
  </InsightCard>
</template>
