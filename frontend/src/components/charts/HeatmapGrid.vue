<script setup lang="ts">
/**
 * Weekday x hour heatmap of the share of seated time in bad posture.
 * Sequential encoding: one hue (Crimson, the "incorrect posture" colour) from light to dark,
 * 5 steps so the legend is readable; empty cells stay neutral. Sharp cells, 2px surface gap,
 * no number on every cell: hover / focus shows the exact values.
 */
import { computed, ref } from 'vue'

interface Cell {
  weekday: number // 0 = Monday
  hour: number
  bad_ratio: number
  minutes: number
}

const props = withDefaults(defineProps<{ cells: Cell[]; minMinutes?: number; summary: string }>(), { minMinutes: 5 })

const DAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']
const DAY_NAMES = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật']
const MIX = [12, 30, 50, 72, 95] // % of Crimson mixed into the card surface, light -> dark

// cells with too little sitting are noise: shown as "little data", not coloured
const usable = computed(() => props.cells.filter((c) => c.minutes >= props.minMinutes))
const hours = computed(() => {
  const hs = props.cells.map((c) => c.hour)
  const lo = hs.length ? Math.min(...hs) : 7
  const hi = hs.length ? Math.max(...hs) : 22
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)
})
// top of the scale: the worst cell rounded up to 10 %, at least 10 %
const top = computed(() => Math.max(0.1, Math.ceil(Math.max(0, ...usable.value.map((c) => c.bad_ratio)) * 10) / 10))
const step = (ratio: number) => Math.min(MIX.length - 1, Math.floor((ratio / top.value) * MIX.length))
const fill = (ratio: number) => `color-mix(in oklab, var(--color-alert) ${MIX[step(ratio)]}%, var(--color-surface))`

const byKey = computed(() => new Map(props.cells.map((c) => [`${c.weekday}-${c.hour}`, c])))
const cell = (d: number, h: number) => byKey.value.get(`${d}-${h}`)
const legend = computed(() =>
  MIX.map((_, i) => ({ i, from: Math.round((top.value * i * 100) / MIX.length), to: Math.round((top.value * (i + 1) * 100) / MIX.length) })),
)

const hover = ref<{ d: number; h: number } | null>(null)
const tip = computed(() => {
  if (!hover.value) return null
  const c = cell(hover.value.d, hover.value.h)
  return { title: `${DAY_NAMES[hover.value.d]}, ${hover.value.h}:00–${hover.value.h + 1}:00`, c }
})
const label = (d: number, h: number) => {
  const c = cell(d, h)
  const when = `${DAY_NAMES[d]} ${h} giờ`
  if (!c) return `${when}: không có dữ liệu`
  return `${when}: ngồi sai ${Math.round(c.bad_ratio * 100)}% trong ${Math.round(c.minutes)} phút`
}
</script>

<template>
  <div>
    <div class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
      <span>Tỉ lệ thời gian ngồi sai</span>
      <span class="flex items-center gap-0.5">
        <span v-for="l in legend" :key="l.i" class="h-3 w-7" :style="{ background: `color-mix(in oklab, var(--color-alert) ${MIX[l.i]}%, var(--color-surface))` }" :title="`${l.from}–${l.to}%`" />
      </span>
      <span class="num">0–{{ Math.round(top * 100) }}%</span>
      <span class="flex items-center gap-1.5"><span class="size-3 border border-line bg-subtle" /> Ít hoặc không có dữ liệu</span>
    </div>

    <div class="relative overflow-x-auto" role="img" :aria-label="summary">
      <table class="border-separate" style="border-spacing: 2px">
        <thead>
          <tr>
            <th class="w-8" />
            <th v-for="h in hours" :key="h" class="num min-w-7 px-0 pb-1 text-center text-[11px] font-normal text-muted">
              {{ h % 2 === 0 ? h : '' }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(day, d) in DAYS" :key="day">
            <th class="pr-2 text-left text-[11px] font-normal text-muted">{{ day }}</th>
            <td
              v-for="h in hours"
              :key="h"
              tabindex="0"
              class="h-7 min-w-7 p-0 outline-none focus-visible:ring-2 focus-visible:ring-ink"
              :class="cell(d, h) && cell(d, h)!.minutes >= minMinutes ? '' : 'border border-line bg-subtle'"
              :style="cell(d, h) && cell(d, h)!.minutes >= minMinutes ? { background: fill(cell(d, h)!.bad_ratio) } : undefined"
              :aria-label="label(d, h)"
              @mouseenter="hover = { d, h }"
              @mouseleave="hover = null"
              @focus="hover = { d, h }"
              @blur="hover = null"
            />
          </tr>
        </tbody>
      </table>
    </div>

    <p class="mt-3 h-5 text-xs text-muted" aria-live="polite">
      <template v-if="tip">
        <span class="font-medium text-ink">{{ tip.title }}</span>
        <template v-if="tip.c">
          · ngồi sai <span class="num font-medium text-ink">{{ Math.round(tip.c.bad_ratio * 100) }}%</span> trong
          <span class="num">{{ Math.round(tip.c.minutes) }}</span> phút ngồi
          <template v-if="tip.c.minutes < minMinutes"> (quá ít để tô màu)</template>
        </template>
        <template v-else> · không có dữ liệu</template>
      </template>
      <template v-else>Rê chuột hoặc chọn một ô để xem số liệu.</template>
    </p>
  </div>
</template>
