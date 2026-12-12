<!-- Biểu đồ cột chồng phút ngồi đúng và sai theo từng giờ trong ngày, rê chuột để xem chi tiết. -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useElementWidth } from '@/composables/useElementWidth'
import type { HourStat } from '@/types/iot'

const props = withDefaults(defineProps<{ hourly: HourStat[]; height?: number; summary: string }>(), { height: 180 })

const root = ref<HTMLElement | null>(null)
const width = useElementWidth(root)
const PAD = { top: 18, right: 8, bottom: 24, left: 30 }
const MIN_TICKS = [0, 30, 60]
const hover = ref<number | null>(null)

// Các giờ cần vẽ, nới rộng để luôn có ít nhất 6 cột.
const hours = computed<HourStat[]>(() => {
  if (!props.hourly.length) return []
  const byHour = new Map(props.hourly.map((h) => [h.hour, h]))
  let lo = Math.min(...byHour.keys())
  let hi = Math.max(...byHour.keys())
  while (hi - lo + 1 < 6) {
    if (lo > 0) lo--
    if (hi - lo + 1 < 6 && hi < 23) hi++
  }
  return Array.from({ length: hi - lo + 1 }, (_, i) => byHour.get(lo + i) ?? { hour: lo + i, good_minutes: 0, bad_minutes: 0, neck_deg: null, alerts: 0 })
})

const plotW = computed(() => Math.max(0, width.value - PAD.left - PAD.right))
const plotH = computed(() => props.height - PAD.top - PAD.bottom)
const band = computed(() => plotW.value / Math.max(1, hours.value.length))
const barW = computed(() => Math.min(22, band.value * 0.62))
// Đổi số phút sang tọa độ dọc.
const yMin = (v: number) => PAD.top + plotH.value - (Math.min(v, 60) / 60) * plotH.value
const cx = (i: number) => PAD.left + band.value * i + band.value / 2

const bars = computed(() =>
  hours.value.map((h, i) => {
    const yGood = yMin(h.good_minutes)
    const yTop = yMin(h.good_minutes + h.bad_minutes)
    return {
      ...h,
      i,
      x: cx(i) - barW.value / 2,
      good: { y: yGood, h: PAD.top + plotH.value - yGood },
      bad: { y: yTop, h: Math.max(0, yGood - yTop - (h.good_minutes > 0 && h.bad_minutes > 0 ? 2 : 0)) },
    }
  }),
)
const labelEvery = computed(() => Math.max(1, Math.ceil(hours.value.length / Math.max(2, Math.floor(plotW.value / 30)))))

const tip = computed(() => (hover.value === null ? null : hours.value[hover.value] ?? null))
// Phút làm tròn.
const m = (v: number) => `${Math.round(v)} phút`
</script>

<template>
  <div>
    <div class="mb-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-muted">
      <span class="flex items-center gap-1.5"><span class="size-2.5 bg-safe" />Đúng</span>
      <span class="flex items-center gap-1.5"><span class="size-2.5 bg-alert" />Sai</span>
    </div>

    <div ref="root" class="relative w-full" :style="{ height: `${height}px` }">
      <svg v-if="width" :width="width" :height="height" role="img" :aria-label="summary" class="block">
        <g>
          <template v-for="t in MIN_TICKS" :key="t">
            <line :x1="PAD.left" :x2="width - PAD.right" :y1="yMin(t)" :y2="yMin(t)" stroke="var(--color-line)" />
            <text :x="PAD.left - 6" :y="yMin(t)" text-anchor="end" dominant-baseline="middle" class="num fill-muted text-[10px]">{{ t }}</text>
          </template>
          <text :x="PAD.left - 6" :y="PAD.top - 9" text-anchor="end" class="fill-muted text-[10px]">phút</text>
        </g>

        <rect v-if="tip" :x="PAD.left + band * hover!" :y="PAD.top" :width="band" :height="plotH" fill="var(--color-subtle)" />

        <g v-for="b in bars" :key="b.hour">
          <rect v-if="b.good.h > 0" :x="b.x" :y="b.good.y" :width="barW" :height="b.good.h" fill="var(--color-safe)" />
          <rect v-if="b.bad.h > 0" :x="b.x" :y="b.bad.y" :width="barW" :height="b.bad.h" fill="var(--color-alert)" />
          <text
            v-if="b.i % labelEvery === 0"
            :x="cx(b.i)"
            :y="height - 6"
            text-anchor="middle"
            class="num text-[10px]"
            :class="hover === b.i ? 'fill-ink font-semibold' : 'fill-muted'"
          >
            {{ b.hour }}h
          </text>
        </g>

        <rect
          v-for="(h, i) in hours"
          :key="`h${h.hour}`"
          :x="PAD.left + band * i"
          :y="0"
          :width="band"
          :height="height"
          fill="transparent"
          @mouseenter="hover = i"
          @mouseleave="hover = null"
        />
      </svg>
    </div>

    <p class="mt-2 min-h-5 text-xs text-muted" aria-live="polite">
      <template v-if="tip">
        <span class="num font-medium text-ink">{{ tip.hour }}:00–{{ tip.hour + 1 }}:00</span>
        · đúng <span class="num text-ink">{{ m(tip.good_minutes) }}</span> · sai <span class="num text-ink">{{ m(tip.bad_minutes) }}</span>
        <template v-if="tip.neck_deg !== null"> · góc cổ <span class="num text-ink">{{ tip.neck_deg }}°</span></template>
        <template v-if="tip.alerts"> · <span class="num text-alert">{{ tip.alerts }} cảnh báo</span></template>
      </template>
      <template v-else>Rê chuột lên một giờ để xem số liệu</template>
    </p>
  </div>
</template>
