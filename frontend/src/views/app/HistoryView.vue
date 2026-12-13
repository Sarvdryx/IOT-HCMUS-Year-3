<!-- Trang Lịch sử: điểm so với kỳ trước, chuỗi ngày đạt, lịch điểm theo ngày kèm nhận xét thói quen, chi tiết ngày, cảnh báo và dữ liệu gốc. -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { iotApi, type HistoryRange } from '@/api/iot'
import AlertList from '@/components/alerts/AlertList.vue'
import AnalyticsPanel from '@/components/analytics/AnalyticsPanel.vue'
import CalendarHeatmap from '@/components/charts/CalendarHeatmap.vue'
import DayDetail from '@/components/history/DayDetail.vue'
import RawDataPanel from '@/components/history/RawDataPanel.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import KpiCell from '@/components/ui/KpiCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import type { DailySummary } from '@/types/iot'
import { fmtDateRange, fmtDayShort, fmtMinutes } from '@/utils/format'

const DAYS: Record<HistoryRange, number> = { week: 7, month: 30, quarter: 90 }
const PERIOD: Record<HistoryRange, string> = { week: '7 ngày', month: '30 ngày', quarter: '90 ngày' }
const UNIT: Record<HistoryRange, string> = { week: 'tuần', month: 'tháng', quarter: 'quý' }
const RANGE_OPTIONS = (Object.keys(PERIOD) as HistoryRange[]).map((value) => ({ value, label: PERIOD[value] }))
// Điểm tối thiểu để một ngày được tính vào chuỗi.
const STREAK_GOAL = 70

const range = ref<HistoryRange>('week')
const rows = ref<DailySummary[] | null>(null)
const prev = ref<DailySummary[]>([])
const loading = ref(false)
const selected = ref<string | null>(null)

// Ngày có dữ liệu ngồi hay không.
const active = (d: DailySummary) => d.good_minutes + d.bad_minutes > 0

// Tải kỳ hiện tại kèm kỳ trước liền kề để so sánh.
async function load(): Promise<void> {
  loading.value = true
  try {
    const all = await iotApi.history(range.value, true)
    const n = DAYS[range.value]
    rows.value = all.slice(-n)
    prev.value = all.slice(0, Math.max(0, all.length - n))
  } catch {
    rows.value = []
    prev.value = []
  } finally {
    loading.value = false
  }
  const last = [...(rows.value ?? [])].reverse().find(active) ?? rows.value?.[rows.value.length - 1]
  selected.value = last?.date ?? null
}
watch(range, load, { immediate: true })

// Trung bình một cột, chỉ tính ngày có dữ liệu.
const avgOf = (list: DailySummary[], f: (d: DailySummary) => number) => {
  const xs = list.filter(active)
  return xs.length ? Math.round((xs.reduce((s, d) => s + f(d), 0) / xs.length) * 10) / 10 : null
}
const activeDays = computed(() => rows.value?.filter(active).length ?? 0)
const avgScore = computed(() => (rows.value ? avgOf(rows.value, (d) => d.score) : null))
const prevScore = computed(() => avgOf(prev.value, (d) => d.score))
const avgGood = computed(() => (rows.value ? avgOf(rows.value, (d) => d.good_minutes) : null))
const totalAlerts = computed(() => rows.value?.reduce((s, d) => s + d.alerts, 0) ?? null)
const prevAlerts = computed(() => (prev.value.some(active) ? prev.value.reduce((s, d) => s + d.alerts, 0) : null))
const best = computed(() => rows.value?.filter(active).reduce<DailySummary | null>((a, b) => (!a || b.score > a.score ? b : a), null) ?? null)

type Delta = { text: string; tone: 'safe' | 'alert' | 'neutral' }
const prevGood = computed(() => avgOf(prev.value, (d) => d.good_minutes))
// Badge chênh lệch: higherIsBetter quyết định màu, pct=true hiện phần trăm.
function delta(cur: number | null, old: number | null, higherIsBetter: boolean, pct: boolean, unit = ''): Delta | null {
  if (cur === null || old === null) return null
  const raw = pct ? (old === 0 ? null : ((cur - old) / old) * 100) : cur - old
  if (raw === null) return null
  const d = Math.round(raw)
  if (d === 0) return { text: '0' + (pct ? '%' : unit), tone: 'neutral' }
  return { text: `${d > 0 ? '▲' : '▼'} ${Math.abs(d)}${pct ? '%' : unit}`, tone: d > 0 === higherIsBetter ? 'safe' : 'alert' }
}
const vsPrev = computed(() => `so với ${PERIOD[range.value]} trước`)
const scoreDelta = computed(() => delta(avgScore.value, prevScore.value, true, false, ' điểm'))
const goodDelta = computed(() => delta(avgGood.value, prevGood.value, true, true))
const alertDelta = computed(() => delta(totalAlerts.value, prevAlerts.value, false, true))

// Số ngày liên tiếp đạt điểm tính lùi từ hôm nay.
const streak = computed(() => {
  const list = rows.value ?? []
  let i = list.length - 1
  if (i >= 0 && !active(list[i]!)) i--
  let n = 0
  for (; i >= 0 && active(list[i]!) && list[i]!.score >= STREAK_GOAL; i--) n++
  return n
})
// Chuỗi dài nhất trong kỳ.
const bestStreak = computed(() => {
  let run = 0
  let top = 0
  for (const d of rows.value ?? []) {
    run = active(d) && d.score >= STREAK_GOAL ? run + 1 : 0
    top = Math.max(top, run)
  }
  return top
})
// Khoảng ngày đang xem.
const spanTitle = computed(() => {
  const list = rows.value
  if (!list?.length) return PERIOD[range.value]
  return fmtDateRange(list[0]!.date, list[list.length - 1]!.date)
})
const selectedDay = computed(() => rows.value?.find((d) => d.date === selected.value) ?? null)


// Xuất bảng ra file CSV.
function exportCsv(): void {
  if (!rows.value) return
  const head = 'date,score,good_minutes,bad_minutes,away_minutes,alerts,avg_neck_angle_deg'
  const body = rows.value.map((d) => [d.date, d.score, d.good_minutes, d.bad_minutes, d.away_minutes, d.alerts, d.avg_neck_angle_deg].join(','))
  const blob = new Blob([[head, ...body].join('\n')], { type: 'text/csv' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `posture-${range.value}.csv`
  a.click()
  URL.revokeObjectURL(a.href)
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader title="Lịch sử" description="Dữ liệu ghi nhận tư thế hàng ngày">
      <template #actions>
        <SegmentedControl v-model="range" label="Khoảng thời gian" :options="RANGE_OPTIONS" />
        <button class="btn-secondary" :disabled="!rows" @click="exportCsv"><AppIcon name="file" :size="16" /> Xuất CSV</button>
      </template>
    </PageHeader>

    <div class="space-y-4">
      <InsightCard title="Tổng quan" :meta="spanTitle" flush>
        <div class="grid grid-cols-1 gap-px bg-line sm:grid-cols-2 xl:grid-cols-4">
          <KpiCell
            label="Điểm trung bình"
            :value="rows ? avgScore ?? '—' : null"
            unit="/100"
            :delta="scoreDelta"
            :note="scoreDelta ? vsPrev : rows ? `${activeDays}/${rows.length} ngày có dữ liệu` : undefined"
          />
          <KpiCell label="Ngồi đúng mỗi ngày" :value="rows ? (avgGood === null ? '—' : fmtMinutes(Math.round(avgGood))) : null" :delta="goodDelta" :note="goodDelta ? vsPrev : undefined" />
          <KpiCell label="Chuỗi ngày đạt" :value="rows ? streak : null" unit="ngày" :note="rows ? `Điểm ≥ ${STREAK_GOAL} · dài nhất ${bestStreak} ngày` : undefined" />
          <KpiCell label="Cảnh báo" :value="totalAlerts" :delta="alertDelta" :note="alertDelta ? vsPrev : undefined" />
        </div>
      </InsightCard>

      <div class="grid gap-4 xl:grid-cols-[minmax(0,8fr)_minmax(0,5fr)]">
        <div class="flex min-w-0 flex-col gap-4">
          <InsightCard :title="`Số liệu ${UNIT[range]}`" :meta="best ? `Ngày tốt nhất ${fmtDayShort(best.date)} · ${best.score} điểm` : undefined">
            <SkeletonBlock v-if="loading || !rows" height="280px" />
            <CalendarHeatmap v-else :days="rows" :mode="range" :selected="selected" :best="best?.date ?? null" summary="Điểm tư thế theo ngày" @select="selected = $event" />
          </InsightCard>
          <AnalyticsPanel class="flex-1" :range="range" />
        </div>
        <DayDetail v-if="selectedDay" :day="selectedDay" />
        <InsightCard v-else title="Chi tiết ngày"><SkeletonBlock height="280px" /></InsightCard>
      </div>
    </div>


    <AlertList :day="selected" />

    <RawDataPanel :day="selected" />
  </div>
</template>
