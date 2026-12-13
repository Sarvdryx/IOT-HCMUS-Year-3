<!-- Chi tiết một ngày trên trang Lịch sử: phiên Pomodoro, biểu đồ theo giờ (phút đúng/sai, góc cổ, cảnh báo) và danh sách cảnh báo. -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { iotApi } from '@/api/iot'
import HourlyChart from '@/components/charts/HourlyChart.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import { ALERT_LABEL } from '@/constants/iot'
import type { DailySummary, DayDetail } from '@/types/iot'
import { fmtDayShort, fmtMinutes } from '@/utils/format'

const props = defineProps<{ day: DailySummary }>()

const DAY_NAMES = ['Chủ nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy']

const detail = ref<DayDetail | null>(null)
const failed = ref(false)
// Tải số liệu của ngày đang chọn; bỏ kết quả cũ nếu đã đổi ngày.
async function load(date: string): Promise<void> {
  detail.value = null
  failed.value = false
  try {
    const d = await iotApi.day(date)
    if (props.day.date === date) detail.value = d
  } catch {
    if (props.day.date === date) failed.value = true
  }
}
watch(() => props.day.date, load, { immediate: true })

const title = computed(() => `${DAY_NAMES[new Date(`${props.day.date}T00:00:00`).getDay()]}, ${fmtDayShort(props.day.date)}`)
const hasData = computed(() => props.day.good_minutes + props.day.bad_minutes > 0)
// Giờ phút của cảnh báo.
const hm = (iso: string) => new Date(iso).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
// Phút sang dạng 1h 20m.
const mins = (v: number | null) => (v === null ? '—' : fmtMinutes(Math.round(v)))

const focus = computed(() => detail.value?.focus ?? null)
const focusStats = computed(() => {
  const f = focus.value
  if (!f || !f.count) return []
  return [
    { label: 'Phiên tập trung', value: `${f.completed}/${f.count}`, note: 'Hoàn thành trên tổng số', alert: f.completed < f.count / 2 },
    { label: 'Thời gian tập trung', value: mins(f.focus_min), note: 'Cộng các phiên', alert: false },
    { label: 'Điểm khi tập trung', value: f.score === null ? '—' : String(f.score), note: `Điểm cả ngày ${props.day.score}`, alert: f.score !== null && f.score < props.day.score },
  ]
})
</script>

<template>
  <InsightCard title="Chi tiết ngày" :meta="title" aria-live="polite">
    <p v-if="!hasData && !day.alerts" class="text-sm text-muted">Không ghi nhận tư thế trong ngày này</p>
    <template v-else>
      <SkeletonBlock v-if="!detail && !failed" height="320px" />
      <p v-else-if="failed" class="text-sm text-alert">Không tải được chi tiết ngày</p>
      <template v-else-if="detail">
        <p class="eyebrow mb-3">Phiên Pomodoro</p>
        <p v-if="!focusStats.length" class="text-sm text-muted">Không bật Pomodoro trong ngày này</p>
        <template v-else>
          <dl class="grid grid-cols-3 gap-4">
            <div v-for="s in focusStats" :key="s.label" class="min-w-0">
              <dt class="truncate text-xs text-muted">{{ s.label }}</dt>
              <dd class="num mt-1 text-xl font-semibold tracking-tight" :class="s.alert ? 'text-alert' : 'text-ink'">{{ s.value }}</dd>
              <dd class="mt-0.5 truncate text-[11px]" :class="s.alert ? 'text-alert' : 'text-muted'">{{ s.note }}</dd>
            </div>
          </dl>
          <ul class="mt-4 max-h-48 space-y-2 overflow-auto">
            <li v-for="s in focus!.sessions" :key="s.started_at" class="flex items-baseline gap-3 text-sm">
              <span class="num w-24 shrink-0 text-xs text-muted">{{ hm(s.started_at) }} – {{ hm(s.ended_at) }}</span>
              <span class="num text-ink">{{ s.actual_min }}/{{ s.planned_min }} phút</span>
              <span class="text-xs" :class="s.completed ? 'text-safe' : 'text-muted'">{{ s.completed ? 'Hoàn thành' : 'Dừng sớm' }}</span>
              <span class="num ml-auto text-xs text-muted">
                {{ s.score === null ? 'Không có dữ liệu tư thế' : `Điểm ${s.score}` }}
              </span>
            </li>
          </ul>
        </template>

        <div class="mt-6 border-t border-line pt-6">
          <p class="eyebrow mb-3">Theo giờ</p>
          <HourlyChart
            v-if="detail.hourly.length"
            :hourly="detail.hourly"
            :summary="`Phút ngồi đúng và sai theo giờ, ${title}`"
          />
          <p v-else class="text-sm text-muted">Không có dữ liệu theo giờ</p>
        </div>

        <div v-if="detail.alerts.length" class="mt-6 border-t border-line pt-6">
          <p class="eyebrow mb-3">Cảnh báo ({{ detail.alerts.length }})</p>
          <ul class="max-h-48 space-y-2 overflow-auto">
            <li v-for="a in detail.alerts" :key="a.id" class="flex items-baseline gap-3 text-sm">
              <span class="num w-11 shrink-0 text-xs text-muted">{{ hm(a.ts) }}</span>
              <span class="text-ink">{{ ALERT_LABEL[a.type] ?? a.type }}</span>
              <span v-if="a.sos_sent" class="ml-auto text-[11px] font-semibold tracking-[0.08em] text-alert uppercase">SOS</span>
            </li>
          </ul>
        </div>
      </template>
    </template>
  </InsightCard>
</template>
