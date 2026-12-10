<script setup lang="ts">
/** History -> Phân tích: alerts, reaction time, sessions, fatigue, weekday x hour heatmap, insights. */
import { computed, ref, watch } from 'vue'
import { iotApi, type HistoryRange } from '@/api/iot'
import ColumnChart from '@/components/charts/ColumnChart.vue'
import HeatmapGrid from '@/components/charts/HeatmapGrid.vue'
import LineChart from '@/components/charts/LineChart.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatTile from '@/components/ui/StatTile.vue'
import { ALERT_LABEL } from '@/constants/iot'
import type { AlertTypeStat, AnalyticsData } from '@/types/iot'
import { fmtDayShort } from '@/utils/format'

const props = defineProps<{ range: HistoryRange }>()

const data = ref<AnalyticsData | null>(null)
const failed = ref(false)
async function load(): Promise<void> {
  data.value = null
  failed.value = false
  try {
    data.value = await iotApi.analytics(props.range)
  } catch {
    failed.value = true
  }
}
watch(() => props.range, load, { immediate: true })

const PERIOD = { week: '7 ngày', month: '30 ngày', quarter: '90 ngày' } as const
const prevLabel = computed(() => `${PERIOD[props.range]} trước đó`)

function fmtSec(s: number | null): string {
  if (s === null) return '—'
  const r = Math.round(s)
  if (r < 60) return `${r} giây`
  const m = Math.floor(r / 60)
  return r % 60 ? `${m} phút ${r % 60} giây` : `${m} phút`
}
const fmtMin = (m: number | null) => (m === null ? '—' : m >= 60 ? `${Math.floor(m / 60)} giờ ${Math.round(m % 60)} phút` : `${Math.round(m)} phút`)
const pct = (x: number | null) => (x === null ? '—' : `${Math.round(x * 100)}%`)

const fix = computed(() => data.value?.fix_time ?? null)
const fixCaption = computed(() => {
  const f = fix.value
  if (!f || f.avg_s === null) return 'Chưa có cảnh báo ngồi sai trong kỳ'
  const parts = [`Trung vị ${fmtSec(f.median_s)}`, `${f.samples} lần`]
  if (f.prev_avg_s !== null) parts.unshift(`${prevLabel.value}: ${fmtSec(f.prev_avg_s)}`)
  return parts.join(' · ')
})
const fixTone = computed(() => {
  const f = fix.value
  if (!f || f.avg_s === null || f.prev_avg_s === null) return 'neutral'
  return f.avg_s < f.prev_avg_s - 1 ? 'safe' : f.avg_s > f.prev_avg_s + 1 ? 'alert' : 'neutral'
})
const sess = computed(() => data.value?.sessions ?? null)

const fixPoints = computed(() => fix.value?.by_day.map((p) => ({ label: fmtDayShort(p.date), value: p.avg_s })) ?? [])
const fatigue = computed(() => data.value?.fatigue ?? [])
const fatigueValues = computed(() => ({ bad: fatigue.value.map((b) => (b.bad_ratio === null ? 0 : Math.round(b.bad_ratio * 1000) / 10)) }))
const fatigueHours = computed(() => Math.round(fatigue.value.reduce((s, b) => s + b.minutes, 0) / 6) / 10)

const alerts = computed(() => data.value?.alerts_by_type ?? [])
const totalAlerts = computed(() => alerts.value.reduce((s, a) => s + a.count, 0))
function change(a: AlertTypeStat): { text: string; cls: string } {
  if (a.prev_count === 0) return a.count ? { text: 'mới', cls: 'text-muted' } : { text: '—', cls: 'text-muted' }
  const d = Math.round(((a.count - a.prev_count) / a.prev_count) * 100)
  if (d === 0) return { text: '0%', cls: 'text-muted' }
  // fewer alerts is the good direction; the arrow carries it, the colour only repeats it
  return d < 0 ? { text: `↓ ${-d}%`, cls: 'text-safe' } : { text: `↑ ${d}%`, cls: 'text-alert' }
}

const TONE = {
  good: { icon: 'checkCircle', cls: 'text-safe' },
  bad: { icon: 'alert', cls: 'text-alert' },
  neutral: { icon: 'info', cls: 'text-muted' },
} as const
</script>

<template>
  <section class="space-y-6" aria-labelledby="analytics-title">
    <div class="flex flex-wrap items-end justify-between gap-4 border-t border-line pt-10">
      <div>
        <p class="eyebrow">Phân tích</p>
        <h2 id="analytics-title" class="mt-1 text-xl font-semibold tracking-tight text-ink">Thói quen ngồi trong {{ PERIOD[range] }}</h2>
      </div>
      <p class="max-w-xl text-sm text-muted">Tính từ dữ liệu tư thế lưu mỗi 5 giây và các cảnh báo của bạn. Các con số so sánh với {{ prevLabel }}.</p>
    </div>

    <p v-if="failed" class="text-sm text-alert">Không tải được số liệu phân tích. Thử tải lại trang.</p>

    <!-- 7. insights -->
    <div class="bento grid-cols-1">
      <BentoCell eyebrow="Nhận xét" title="Điều đáng chú ý">
        <SkeletonBlock v-if="!data" height="120px" />
        <ul v-else class="max-w-3xl space-y-3">
          <li v-for="(i, k) in data.insights" :key="k" class="flex gap-3 text-sm leading-relaxed text-ink">
            <AppIcon :name="TONE[i.tone].icon" :size="18" class="mt-0.5 shrink-0" :class="TONE[i.tone].cls" />
            <span>{{ i.text }}</span>
          </li>
        </ul>
      </BentoCell>
    </div>

    <!-- 2 + 4. reaction time and sessions -->
    <div class="bento grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
      <StatTile label="Thời gian sửa tư thế" :value="data ? fmtSec(fix?.avg_s ?? null) : null" :caption="data ? fixCaption : undefined" :tone="fixTone" />
      <StatTile
        label="Phiên ngồi / ngày"
        :value="sess?.per_day ?? (data ? '—' : null)"
        :caption="sess && sess.count ? `${sess.count} phiên · trung bình ${fmtMin(sess.avg_min)}` : undefined"
      />
      <StatTile
        :label="`Phiên vượt ${sess?.limit_min ?? 45} phút`"
        :value="sess ? `${sess.over_limit}/${sess.count}` : null"
        :tone="sess && sess.count && sess.over_limit / sess.count >= 0.3 ? 'alert' : 'neutral'"
        :caption="sess && sess.count ? `Dài nhất ${fmtMin(sess.longest_min)}` : undefined"
      />
      <StatTile
        label="Lần đứng dậy nghỉ / ngày"
        :value="sess?.breaks_per_day ?? (data ? '—' : null)"
        caption="Rời ghế hơn 2 phút giữa hai phiên"
      />
    </div>

    <!-- 2 (trend) + 5. fatigue -->
    <div class="bento grid-cols-1 xl:grid-cols-2">
      <BentoCell eyebrow="Hiệu quả nhắc nhở" title="Thời gian sửa tư thế sau khi đèn đỏ (giây)">
        <SkeletonBlock v-if="!data" height="220px" />
        <p v-else-if="fix?.avg_s === null" class="text-sm text-muted">Chưa có cảnh báo ngồi sai hoặc ngồi quá gần trong kỳ này.</p>
        <LineChart v-else :points="fixPoints" unit="giây" summary="Thời gian trung bình để ngồi lại đúng tư thế sau khi đèn đỏ, theo ngày" />
        <p class="mt-4 text-xs leading-relaxed text-muted">Đường đi xuống nghĩa là bạn phản ứng với đèn đỏ nhanh hơn: việc nhắc nhở có tác dụng.</p>
      </BentoCell>

      <BentoCell eyebrow="Ngồi càng lâu" title="Tỉ lệ ngồi sai theo thời gian đã ngồi (%)">
        <SkeletonBlock v-if="!data" height="220px" />
        <p v-else-if="fatigueHours === 0" class="text-sm text-muted">Chưa có phiên ngồi nào trong kỳ này.</p>
        <ColumnChart
          v-else
          :labels="fatigue.map((b) => b.label)"
          :series="[{ key: 'bad', label: 'Ngồi sai', color: 'var(--color-alert)' }]"
          :values="fatigueValues"
          unit="%"
          summary="Tỉ lệ thời gian ngồi sai theo số phút đã ngồi liên tục trong phiên"
        />
        <p class="mt-4 text-xs leading-relaxed text-muted">
          Mỗi cột gộp mọi phiên ngồi trong kỳ ({{ fatigueHours }} giờ). Cột cuối cao hơn cột đầu cho thấy tư thế xấu dần khi ngồi lâu.
        </p>
      </BentoCell>
    </div>

    <!-- 3. heatmap -->
    <div class="bento grid-cols-1">
      <BentoCell eyebrow="Theo thời gian trong tuần" title="Khi nào bạn hay ngồi sai">
        <SkeletonBlock v-if="!data" height="240px" />
        <p v-else-if="!data.heatmap.length" class="text-sm text-muted">Chưa có dữ liệu tư thế trong kỳ này.</p>
        <HeatmapGrid v-else :cells="data.heatmap" summary="Bản đồ nhiệt tỉ lệ ngồi sai theo thứ trong tuần và giờ trong ngày" />
      </BentoCell>
    </div>

    <!-- 1. alerts by type -->
    <div class="bento grid-cols-1">
      <BentoCell eyebrow="Cảnh báo" :title="`Tổng hợp theo loại (${totalAlerts} lần)`" flush>
        <SkeletonBlock v-if="!data" height="200px" class="m-8" />
        <p v-else-if="!alerts.length" class="p-8 text-sm text-muted">Không có cảnh báo nào trong kỳ này.</p>
        <div v-else class="overflow-x-auto">
          <table class="table">
            <thead>
              <tr>
                <th>Loại</th>
                <th class="text-right">Số lần</th>
                <th class="text-right">So với {{ prevLabel }}</th>
                <th class="text-right">Tổng thời gian</th>
                <th class="text-right">Trung bình / lần</th>
                <th class="text-right">Lâu nhất</th>
                <th class="text-right">Đã xem</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in alerts" :key="a.type" class="num">
                <td class="font-sans font-medium text-ink">{{ ALERT_LABEL[a.type] ?? a.type }}</td>
                <td class="text-right font-medium">{{ a.count }}</td>
                <td class="text-right" :class="change(a).cls">{{ change(a).text }} <span class="text-muted">({{ a.prev_count }})</span></td>
                <td class="text-right">{{ fmtSec(a.total_s) }}</td>
                <td class="text-right">{{ fmtSec(a.avg_s) }}</td>
                <td class="text-right">{{ fmtSec(a.max_s) }}</td>
                <td class="text-right">{{ pct(a.ack_rate) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </BentoCell>
    </div>
  </section>
</template>
