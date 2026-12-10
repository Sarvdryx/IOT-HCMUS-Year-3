<!-- Trang Lịch sử: thống kê theo ngày, xuất CSV và phân tích chuyên sâu. -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { iotApi, type HistoryRange } from '@/api/iot'
import AnalyticsPanel from '@/components/analytics/AnalyticsPanel.vue'
import ColumnChart from '@/components/charts/ColumnChart.vue'
import LineChart from '@/components/charts/LineChart.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatTile from '@/components/ui/StatTile.vue'
import { useAsync } from '@/composables/useAsync'
import type { DailySummary } from '@/types/iot'
import { fmtDayShort, fmtMinutes, fmtWeekday } from '@/utils/format'

const range = ref<HistoryRange>('week')
const settingsQ = useAsync(iotApi.settings)
const rows = ref<DailySummary[] | null>(null)
const loading = ref(false)
const showTable = ref(false)

// Tải dữ liệu theo khoảng ngày.
async function load(): Promise<void> {
  loading.value = true
  try {
    rows.value = await iotApi.history(range.value)
  } catch {
    rows.value = []
  } finally {
    loading.value = false
  }
}
watch(range, load, { immediate: true })

// Trung bình của một cột.
const avg = (f: (d: DailySummary) => number) => (rows.value?.length ? Math.round((rows.value.reduce((s, d) => s + f(d), 0) / rows.value.length) * 10) / 10 : null)
const avgScore = computed(() => avg((d) => d.score))
const avgGood = computed(() => avg((d) => d.good_minutes))
const avgNeck = computed(() => avg((d) => d.avg_neck_angle_deg))
const totalAlerts = computed(() => rows.value?.reduce((s, d) => s + d.alerts, 0) ?? null)
const best = computed(() => rows.value?.reduce<DailySummary | null>((a, b) => (!a || b.score > a.score ? b : a), null) ?? null)

const labels = computed(() => rows.value?.map((d) => (range.value === 'week' ? fmtWeekday(d.date) : fmtDayShort(d.date))) ?? [])
const values = computed(() => ({ good: rows.value?.map((d) => d.good_minutes) ?? [], bad: rows.value?.map((d) => d.bad_minutes) ?? [] }))
const scorePoints = computed(() => rows.value?.map((d) => ({ label: fmtDayShort(d.date), value: d.score })) ?? [])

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
    <PageHeader eyebrow="Báo cáo" title="Lịch sử & báo cáo" description="Xu hướng tư thế theo ngày và phân tích thói quen ngồi: khi nào hay ngồi sai, phản ứng với cảnh báo nhanh hay chậm.">
      <template #actions>
        <SegmentedControl
          v-model="range"
          label="Khoảng thời gian"
          :options="[
            { value: 'week', label: '7 ngày' },
            { value: 'month', label: '30 ngày' },
            { value: 'quarter', label: '90 ngày' },
          ]"
        />
        <button class="btn-secondary" :disabled="!rows" @click="exportCsv"><AppIcon name="file" :size="16" /> Xuất CSV</button>
      </template>
    </PageHeader>

    <section class="bento grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
      <StatTile label="Điểm trung bình" :value="avgScore" unit="/100" />
      <StatTile label="Ngồi đúng / ngày" :value="avgGood === null ? null : fmtMinutes(Math.round(avgGood))" tone="safe" />
      <StatTile label="Góc cổ trung bình" :value="avgNeck" unit="°" :tone="avgNeck !== null && avgNeck > (settingsQ.data.value?.neck_max_deg ?? 30) ? 'alert' : 'neutral'" />
      <StatTile label="Tổng cảnh báo" :value="totalAlerts" :caption="best ? `Ngày tốt nhất: ${fmtDayShort(best.date)} (${best.score})` : undefined" />
    </section>

    <section class="bento grid-cols-1">
      <BentoCell eyebrow="Phút mỗi ngày" title="Ngồi đúng và ngồi sai">
        <template #actions>
          <button class="btn-ghost" @click="showTable = !showTable">{{ showTable ? 'Xem biểu đồ' : 'Xem bảng số liệu' }}</button>
        </template>
        <SkeletonBlock v-if="loading || !rows" height="260px" />
        <ColumnChart
          v-else-if="!showTable"
          :labels="labels"
          :series="[
            { key: 'good', label: 'Ngồi đúng', color: 'var(--color-safe)' },
            { key: 'bad', label: 'Ngồi sai', color: 'var(--color-alert)' },
          ]"
          :values="values"
          unit="phút"
          :height="260"
          highlight-last
          summary="Phút ngồi đúng và sai mỗi ngày"
        />
        <div v-else class="-mx-8 max-h-96 overflow-auto border-t border-line">
          <table class="table">
            <thead>
              <tr><th>Ngày</th><th class="text-right">Điểm</th><th class="text-right">Đúng</th><th class="text-right">Sai</th><th class="text-right">Góc cổ TB</th><th class="text-right">Cảnh báo</th></tr>
            </thead>
            <tbody>
              <tr v-for="d in [...rows].reverse()" :key="d.date" class="num">
                <td>{{ fmtDayShort(d.date) }} <span class="text-muted">{{ fmtWeekday(d.date) }}</span></td>
                <td class="text-right font-medium">{{ d.score }}</td>
                <td class="text-right">{{ fmtMinutes(d.good_minutes) }}</td>
                <td class="text-right">{{ fmtMinutes(d.bad_minutes) }}</td>
                <td class="text-right">{{ d.avg_neck_angle_deg }}°</td>
                <td class="text-right">{{ d.alerts }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </BentoCell>
    </section>

    <section class="bento grid-cols-1">
      <BentoCell eyebrow="Xu hướng" title="Điểm tư thế theo ngày">
        <SkeletonBlock v-if="loading || !rows" height="220px" />
        <LineChart v-else :points="scorePoints" :threshold="80" threshold-label="Mục tiêu" summary="Điểm tư thế theo ngày" />
      </BentoCell>
    </section>

    <AnalyticsPanel :range="range" />
  </div>
</template>
