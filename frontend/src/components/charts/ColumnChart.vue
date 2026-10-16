<script setup lang="ts">
/**
 * Column chart, one or more stacked series. Sharp bars (CLAUDE.md: radius 0 or 8px),
 * <= 24px wide, 2px surface gap between stacked segments, hairline grid, hover tooltip.
 * Legend is rendered for >= 2 series; a single series is named by the panel title.
 */
import { computed, ref } from 'vue'
import { useElementWidth } from '@/composables/useElementWidth'
import { compact, niceTicks } from './chartUtils'

interface Series {
  key: string
  label: string
  color: string // CSS var() or hex
}

const props = withDefaults(
  defineProps<{
    labels: string[]
    series: Series[]
    values: Record<string, number[]> // series.key -> values aligned with labels
    unit?: string
    height?: number
    highlightLast?: boolean
    /** Accessible description of the chart (screen readers). */
    summary: string
  }>(),
  { unit: '', height: 220, highlightLast: false },
)

const root = ref<HTMLElement | null>(null)
const width = useElementWidth(root)
const PAD = { top: 12, right: 8, bottom: 28, left: 40 }
const hover = ref<number | null>(null)

const totals = computed(() => props.labels.map((_, i) => props.series.reduce((s, se) => s + (props.values[se.key]?.[i] ?? 0), 0)))
const ticks = computed(() => niceTicks(Math.max(...totals.value, 1)))
const yMax = computed(() => ticks.value[ticks.value.length - 1] ?? 1)
const plotW = computed(() => Math.max(0, width.value - PAD.left - PAD.right))
const plotH = computed(() => props.height - PAD.top - PAD.bottom)
const band = computed(() => plotW.value / Math.max(1, props.labels.length))
const barW = computed(() => Math.min(24, band.value * 0.6))
const y = (v: number) => PAD.top + plotH.value - (v / yMax.value) * plotH.value

const bars = computed(() =>
  props.labels.map((label, i) => {
    const cx = PAD.left + band.value * i + band.value / 2
    let acc = 0
    const segs = props.series.map((se, si) => {
      const v = props.values[se.key]?.[i] ?? 0
      const y0 = y(acc)
      acc += v
      const y1 = y(acc)
      const gap = si > 0 && v > 0 ? 2 : 0 // 2px surface gap between stacked segments
      return { key: se.key, color: se.color, x: cx - barW.value / 2, y: y1, h: Math.max(0, y0 - y1 - gap), v }
    })
    return { label, cx, segs, total: acc, i }
  }),
)

// Show at most ~10 x labels so they never collide.
const labelEvery = computed(() => Math.max(1, Math.ceil(props.labels.length / Math.max(2, Math.floor(plotW.value / 56)))))
const fmt = (v: number) => `${Math.round(v * 10) / 10}${props.unit ? ` ${props.unit}` : ''}`
const tip = computed(() => (hover.value === null ? null : bars.value[hover.value] ?? null))
const tipLeft = computed(() => (tip.value ? Math.min(Math.max(tip.value.cx, 80), width.value - 80) : 0))
</script>

<template>
  <div>
    <div v-if="series.length > 1" class="mb-4 flex flex-wrap gap-x-5 gap-y-1">
      <span v-for="s in series" :key="s.key" class="flex items-center gap-2 text-xs text-muted">
        <span class="size-2.5" :style="{ background: s.color }" /> {{ s.label }}
      </span>
    </div>
    <div ref="root" class="relative w-full" :style="{ height: `${height}px` }">
      <svg :width="width" :height="height" role="img" :aria-label="summary" class="block">
        <!-- grid + y ticks -->
        <g>
          <template v-for="t in ticks" :key="t">
            <line :x1="PAD.left" :x2="width - PAD.right" :y1="y(t)" :y2="y(t)" stroke="var(--color-line)" stroke-width="1" />
            <text :x="PAD.left - 8" :y="y(t)" text-anchor="end" dominant-baseline="middle" class="num fill-muted text-[11px]">
              {{ compact(t) }}
            </text>
          </template>
        </g>
        <!-- bars -->
        <g v-for="b in bars" :key="b.i">
          <rect
            v-for="s in b.segs"
            :key="s.key"
            :x="s.x"
            :y="s.y"
            :width="barW"
            :height="s.h"
            :fill="s.color"
            :opacity="hover === null || hover === b.i ? 1 : 0.45"
          />
          <text
            v-if="b.i % labelEvery === 0 || b.i === bars.length - 1"
            :x="b.cx"
            :y="height - 8"
            text-anchor="middle"
            class="fill-muted text-[11px]"
            :class="{ 'fill-ink font-semibold': highlightLast && b.i === bars.length - 1 }"
          >
            {{ b.label }}
          </text>
          <!-- hit target: the whole band, bigger than the mark -->
          <rect
            :x="b.cx - band / 2"
            :y="PAD.top"
            :width="band"
            :height="plotH"
            fill="transparent"
            @mouseenter="hover = b.i"
            @mouseleave="hover = null"
            @focus="hover = b.i"
            @blur="hover = null"
          />
        </g>
      </svg>

      <div
        v-if="tip"
        class="pointer-events-none absolute top-0 z-10 min-w-36 -translate-x-1/2 rounded-md border border-line bg-surface px-3 py-2.5 text-xs"
        :style="{ left: `${tipLeft}px` }"
      >
        <p class="mb-1.5 font-semibold text-ink">{{ tip.label }}</p>
        <p v-for="s in tip.segs" :key="s.key" class="flex items-center justify-between gap-4 text-muted">
          <span class="flex items-center gap-1.5"><span class="size-2" :style="{ background: s.color }" />{{ series.find((x) => x.key === s.key)?.label }}</span>
          <span class="num font-medium text-ink">{{ fmt(s.v) }}</span>
        </p>
      </div>
    </div>
  </div>
</template>
