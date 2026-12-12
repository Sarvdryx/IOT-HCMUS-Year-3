<!-- Lịch điểm tư thế theo ngày: dải tuần, lịch tháng hoặc lưới quý, bấm một ô để xem chi tiết ngày đó. -->
<script setup lang="ts">
import { computed } from 'vue'
import CrownBadge from '@/components/ui/CrownBadge.vue'
import type { DailySummary } from '@/types/iot'
import { fmtDayShort } from '@/utils/format'

const props = defineProps<{ days: DailySummary[]; selected: string | null; best?: string | null; mode: 'week' | 'month' | 'quarter'; summary: string }>()
const emit = defineEmits<{ select: [date: string] }>()

// Vị trí vương miện ở góc phải trên của ô ngày tốt nhất.
const CROWN = 'pointer-events-none absolute top-0 right-0 z-10 translate-x-1/2 -translate-y-1/2 rotate-[20deg]'
const WEEKDAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']
const DAY_NAMES = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật']
// Thang màu theo điểm từ cao xuống thấp.
const LEVELS = [
  { min: 85, bg: '#059669', fg: '#ffffff', label: '≥ 85' },
  { min: 70, bg: '#6ee7b7', fg: '#111827', label: '70–84' },
  { min: 55, bg: '#fcd34d', fg: '#111827', label: '55–69' },
  { min: 40, bg: '#fb923c', fg: '#111827', label: '40–54' },
  { min: 0, bg: '#dc2626', fg: '#ffffff', label: '< 40' },
]

// Ngày có dữ liệu ngồi hay không.
const active = (d: DailySummary) => d.good_minutes + d.bad_minutes > 0
// Thứ trong tuần, Thứ Hai là 0.
const weekday = (ymd: string) => (new Date(`${ymd}T00:00:00`).getDay() + 6) % 7
const level = (score: number) => LEVELS.find((l) => score >= l.min) ?? LEVELS[LEVELS.length - 1]!
const dayNum = (ymd: string) => Number(ymd.slice(8, 10))
const monthNum = (ymd: string) => Number(ymd.slice(5, 7))
// Số ngày trong ô lịch tháng; ngày đầu lịch và mùng 1 kèm tháng.
const dateLabel = (d: DailySummary) =>
  dayNum(d.date) === 1 || d.date === props.days[0]?.date ? `${dayNum(d.date)}/${monthNum(d.date)}` : String(dayNum(d.date))
// Màu nền và chữ của một ngày.
const cellStyle = (d: DailySummary) => (active(d) ? { background: level(d.score).bg, color: level(d.score).fg } : undefined)
const cellClass = (d: DailySummary) => [
  active(d) ? '' : 'border border-line bg-subtle text-muted',
  props.selected === d.date ? 'outline-2 outline-ink' : 'hover:outline-1 hover:outline-ink/40',
]

// Xếp các ngày vào từng tuần bắt đầu từ thứ Hai.
const weeks = computed(() => {
  const out: (DailySummary | null)[][] = []
  let row: (DailySummary | null)[] = Array(props.days.length ? weekday(props.days[0]!.date) : 0).fill(null)
  for (const d of props.days) {
    row.push(d)
    if (row.length === 7) {
      out.push(row)
      row = []
    }
  }
  if (row.length) out.push([...row, ...Array(7 - row.length).fill(null)])
  return out
})
// Nhãn tháng ở cột tuần có ngày mùng 1 hoặc cột đầu (chế độ 90 ngày).
const monthLabel = (col: (DailySummary | null)[], i: number) => {
  const first = col.find((d) => d && (i === 0 || d.date.endsWith('-01')))
  return first ? `Th${monthNum(first.date)}` : ''
}
// Tạo nhãn đọc màn hình cho một ô ngày.
const label = (d: DailySummary) => {
  const when = `${DAY_NAMES[weekday(d.date)]} ${fmtDayShort(d.date)}`
  if (!active(d)) return `${when}: không có dữ liệu`
  return `${when}: điểm ${d.score}, ${d.alerts} cảnh báo${d.date === props.best ? ', ngày tốt nhất' : ''}`
}
</script>

<template>
  <div>
    <div v-if="mode === 'week'" class="grid grid-cols-7 gap-3" role="group" :aria-label="summary">
      <div v-for="d in days" :key="d.date" class="min-w-0">
        <p class="mb-2 text-center text-[11px] text-muted">{{ WEEKDAYS[weekday(d.date)] }}</p>
        <button
          type="button"
          class="relative flex h-24 w-full flex-col justify-between rounded-md p-2.5 text-left outline-offset-2 transition-[outline]"
          :class="cellClass(d)"
          :style="cellStyle(d)"
          :aria-label="label(d)"
          :aria-pressed="selected === d.date"
          @click="emit('select', d.date)"
        >
          <CrownBadge v-if="d.date === best" :size="22" :class="CROWN" />
          <span class="num text-xs font-medium opacity-80">{{ fmtDayShort(d.date) }}</span>
          <span class="num text-2xl font-semibold tracking-tight">{{ active(d) ? d.score : '—' }}</span>
        </button>
      </div>
    </div>

    <div v-else-if="mode === 'month'" role="group" :aria-label="summary">
      <div class="mb-2 grid grid-cols-7 gap-3">
        <p v-for="w in WEEKDAYS" :key="w" class="text-center text-[11px] text-muted">{{ w }}</p>
      </div>
      <div class="grid grid-cols-7 gap-3">
        <template v-for="(row, ri) in weeks" :key="ri">
          <template v-for="(d, ci) in row" :key="`${ri}-${ci}`">
            <button
              v-if="d"
              type="button"
              class="relative flex h-16 min-w-0 flex-col justify-between rounded-md px-2 py-1.5 text-left outline-offset-2 transition-[outline]"
              :class="cellClass(d)"
              :style="cellStyle(d)"
              :aria-label="label(d)"
              :aria-pressed="selected === d.date"
              @click="emit('select', d.date)"
            >
              <CrownBadge v-if="d.date === best" :size="22" :class="CROWN" />
              <span class="num text-[11px] font-medium opacity-80">{{ dateLabel(d) }}</span>
              <span class="num self-end text-lg leading-none font-semibold tracking-tight">{{ active(d) ? d.score : '—' }}</span>
            </button>
            <span v-else class="h-16" />
          </template>
        </template>
      </div>
    </div>

    <div v-else class="overflow-x-auto" role="group" :aria-label="summary">
      <table class="border-separate" style="border-spacing: 8px">
        <thead>
          <tr>
            <th class="w-8" />
            <th v-for="(col, i) in weeks" :key="i" class="h-4 px-0 text-left text-[11px] font-normal whitespace-nowrap text-muted">{{ monthLabel(col, i) }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(w, ri) in WEEKDAYS" :key="w">
            <th class="pr-2 text-left text-[11px] font-normal text-muted">{{ ri % 2 === 0 ? w : '' }}</th>
            <td v-for="(col, ci) in weeks" :key="ci" class="p-0">
              <button
                v-if="col[ri]"
                type="button"
                class="relative block size-8 rounded-md outline-offset-2 transition-[outline]"
                :class="cellClass(col[ri]!)"
                :style="cellStyle(col[ri]!)"
                :aria-label="label(col[ri]!)"
                :aria-pressed="selected === col[ri]!.date"
                @click="emit('select', col[ri]!.date)"
              >
                <CrownBadge v-if="col[ri]!.date === best" :size="16" :class="CROWN" />
              </button>
              <span v-else class="block size-8" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
      <span>Điểm tư thế</span>
      <span v-for="l in [...LEVELS].reverse()" :key="l.min" class="flex items-center gap-1.5">
        <span class="size-3" :style="{ background: l.bg }" />
        <span class="num">{{ l.label }}</span>
      </span>
      <span class="flex items-center gap-1.5"><span class="size-3 border border-line bg-subtle" /> Không có dữ liệu</span>
      <span v-if="best" class="flex items-center gap-1.5"><CrownBadge :size="16" class="rotate-[20deg]" /> Ngày tốt nhất</span>
    </div>
  </div>
</template>
