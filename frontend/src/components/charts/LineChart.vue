<script setup lang="ts">
/**
 * Single-series line (2px, data blue) with an optional threshold reference line,
 * crosshair + tooltip on hover. `null` values break the line (no data = no ink).
 */
import { computed, ref } from 'vue'
import { useElementWidth } from '@/composables/useElementWidth'
import { niceTicks } from './chartUtils'

const props = withDefaults(
  defineProps<{
    points: { label: string; value: number | null }[]
    unit?: string
    threshold?: number | null
    thresholdLabel?: string
    height?: number
    /** Accessible description of the chart (screen readers). */
    summary: string
  }>(),
  { unit: '', threshold: null, thresholdLabel: 'Ngưỡng', height: 220 },
)

const root = ref<HTMLElement | null>(null)
const width = useElementWidth(root)
const PAD = { top: 16, right: 16, bottom: 28, left: 40 }
const hover = ref<number | null>(null)

const maxV = computed(() => Math.max(props.threshold ?? 0, ...props.points.map((p) => p.value ?? 0), 1))
const ticks = computed(() => niceTicks(maxV.value * 1.1))
const yMax = computed(() => ticks.value[ticks.value.length - 1] ?? 1)
const plotW = computed(() => Math.max(0, width.value - PAD.left - PAD.right))
const plotH = computed(() => props.height - PAD.top - PAD.bottom)
const step = computed(() => plotW.value / Math.max(1, props.points.length - 1))
const x = (i: number) => PAD.left + i * step.value
const y = (v: number) => PAD.top + plotH.value - (v / yMax.value) * plotH.value

const path = computed(() => {
  let d = ''
  let pen = false
  props.points.forEach((p, i) => {
    if (p.value === null) {
      pen = false
      return
    }
    d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.value).toFixed(1)} `
    pen = true
  })
  return d.trim()
})

const lastIdx = computed(() => {
  for (let i = props.points.length - 1; i >= 0; i--) if (props.points[i]?.value !== null) return i
  return -1
})
const labelEvery = computed(() => Math.max(1, Math.ceil(props.points.length / Math.max(2, Math.floor(plotW.value / 48)))))

function onMove(e: MouseEvent): void {
  const rect = (e.currentTarget as SVGRectElement).getBoundingClientRect()
  const i = Math.round((e.clientX - rect.left) / step.value)
  hover.value = Math.min(Math.max(i, 0), props.points.length - 1)
}
const hp = computed(() => (hover.value === null ? null : props.points[hover.value] ?? null))
const fmt = (v: number | null) => (v === null ? 'Không có dữ liệu' : `${v}${props.unit}`)
</script>

<template>
  <div ref="root" class="relative w-full" :style="{ height: `${height}px` }">
    <svg :width="width" :height="height" role="img" :aria-label="summary" class="block">
      <template v-for="t in ticks" :key="t">
        <line :x1="PAD.left" :x2="width - PAD.right" :y1="y(t)" :y2="y(t)" stroke="var(--color-line)" stroke-width="1" />
        <text :x="PAD.left - 8" :y="y(t)" text-anchor="end" dominant-baseline="middle" class="num fill-muted text-[11px]">{{ t }}</text>
      </template>

      <g v-if="threshold !== null">
        <line :x1="PAD.left" :x2="width - PAD.right" :y1="y(threshold)" :y2="y(threshold)" stroke="var(--color-alert)" stroke-width="1" />
        <text :x="width - PAD.right" :y="y(threshold) - 6" text-anchor="end" class="fill-alert text-[11px] font-medium">
          {{ thresholdLabel }} {{ threshold }}{{ unit }}
        </text>
      </g>

      <path :d="path" fill="none" stroke="var(--color-data)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />

      <!-- end marker + direct label (selective: last point only) -->
      <g v-if="lastIdx >= 0 && hover === null">
        <circle :cx="x(lastIdx)" :cy="y(points[lastIdx]?.value ?? 0)" r="6" fill="var(--color-surface)" />
        <circle :cx="x(lastIdx)" :cy="y(points[lastIdx]?.value ?? 0)" r="4" fill="var(--color-data)" />
        <text :x="x(lastIdx) + 10" :y="y(points[lastIdx]?.value ?? 0)" dominant-baseline="middle" class="num fill-ink text-[12px] font-semibold">
          {{ points[lastIdx]?.value }}{{ unit }}
        </text>
      </g>

      <template v-for="(p, i) in points" :key="p.label">
        <text v-if="i % labelEvery === 0" :x="x(i)" :y="height - 8" text-anchor="middle" class="fill-muted text-[11px]">{{ p.label }}</text>
      </template>

      <!-- crosshair -->
      <g v-if="hover !== null && hp">
        <line :x1="x(hover)" :x2="x(hover)" :y1="PAD.top" :y2="PAD.top + plotH" stroke="var(--color-ink)" stroke-opacity="0.25" stroke-width="1" />
        <template v-if="hp.value !== null">
          <circle :cx="x(hover)" :cy="y(hp.value)" r="6" fill="var(--color-surface)" />
          <circle :cx="x(hover)" :cy="y(hp.value)" r="4" fill="var(--color-data)" />
        </template>
      </g>
      <rect :x="PAD.left - step / 2" :y="PAD.top" :width="plotW + step" :height="plotH" fill="transparent" @mousemove="onMove" @mouseleave="hover = null" />
    </svg>

    <div
      v-if="hover !== null && hp"
      class="pointer-events-none absolute top-0 z-10 -translate-x-1/2 rounded-md border border-line bg-surface px-3 py-2 text-xs whitespace-nowrap"
      :style="{ left: `${Math.min(Math.max(x(hover), 70), width - 70)}px` }"
    >
      <p class="text-muted">{{ hp.label }}</p>
      <p class="num mt-0.5 font-semibold text-ink">{{ fmt(hp.value) }}</p>
    </div>
  </div>
</template>
