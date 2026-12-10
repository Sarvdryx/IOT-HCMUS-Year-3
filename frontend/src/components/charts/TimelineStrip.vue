<!-- Dải dòng thời gian trạng thái tư thế trong ngày. -->
<script setup lang="ts">
import { computed, ref } from 'vue'
import type { PostureStatus, StatusSegment } from '@/types/iot'

const props = defineProps<{ segments: StatusSegment[] }>()

const COLOR: Record<PostureStatus, string> = {
  good: 'var(--color-safe)',
  bad: 'var(--color-alert)',
  away: 'var(--color-line)',
}
const LABEL: Record<PostureStatus, string> = { good: 'Tư thế đúng', bad: 'Sai tư thế', away: 'Vắng mặt' }
const KEYS: PostureStatus[] = ['good', 'bad', 'away']

const t0 = computed(() => new Date(props.segments[0]?.start ?? Date.now()).getTime())
const t1 = computed(() => new Date(props.segments[props.segments.length - 1]?.end ?? Date.now()).getTime())
const span = computed(() => Math.max(1, t1.value - t0.value))
// Định dạng giờ phút.
const hm = (iso: string) => new Date(iso).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
// Độ dài đoạn tính bằng phút.
const mins = (s: StatusSegment) => Math.round((new Date(s.end).getTime() - new Date(s.start).getTime()) / 60000)

const parts = computed(() =>
  props.segments.map((s, i) => ({
    ...s,
    i,
    left: ((new Date(s.start).getTime() - t0.value) / span.value) * 100,
    width: ((new Date(s.end).getTime() - new Date(s.start).getTime()) / span.value) * 100,
  })),
)
const totals = computed(() => {
  const acc: Record<PostureStatus, number> = { good: 0, bad: 0, away: 0 }
  props.segments.forEach((s) => (acc[s.status] += mins(s)))
  return acc
})
const hover = ref<number | null>(null)
const hs = computed(() => (hover.value === null ? null : parts.value[hover.value] ?? null))
const ticks = computed(() => {
  const out: { pct: number; label: string }[] = []
  const start = new Date(t0.value)
  start.setMinutes(0, 0, 0)
  for (let t = start.getTime() + 3600_000; t < t1.value; t += 2 * 3600_000) {
    out.push({ pct: ((t - t0.value) / span.value) * 100, label: `${new Date(t).getHours()}h` })
  }
  return out
})
</script>

<template>
  <div>
    <div class="relative">
      <div class="relative h-10 w-full bg-subtle" role="img" :aria-label="`Dòng thời gian tư thế hôm nay: ${totals.good} phút đúng, ${totals.bad} phút sai`">
        <div
          v-for="p in parts"
          :key="p.i"
          class="absolute inset-y-0 border-r-2 border-surface transition-opacity"
          :style="{ left: `${p.left}%`, width: `${p.width}%`, background: COLOR[p.status], opacity: hover === null || hover === p.i ? 1 : 0.4 }"
          @mouseenter="hover = p.i"
          @mouseleave="hover = null"
        />
      </div>
      <div
        v-if="hs"
        class="pointer-events-none absolute bottom-12 z-10 -translate-x-1/2 rounded-md border border-line bg-surface px-3 py-2 text-xs whitespace-nowrap"
        :style="{ left: `${Math.min(Math.max(hs.left + hs.width / 2, 12), 88)}%` }"
      >
        <p class="font-semibold text-ink">{{ LABEL[hs.status] }}</p>
        <p class="num mt-0.5 text-muted">{{ hm(hs.start) }} – {{ hm(hs.end) }} · {{ mins(hs) }} phút</p>
      </div>
      <div class="relative mt-2 h-4">
        <span v-for="t in ticks" :key="t.label" class="num absolute -translate-x-1/2 text-[11px] text-muted" :style="{ left: `${t.pct}%` }">{{ t.label }}</span>
      </div>
    </div>
    <div class="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-xs">
      <span v-for="k in KEYS" :key="k" class="flex items-center gap-2 text-muted">
        <span class="size-2.5" :style="{ background: COLOR[k] }" />
        {{ LABEL[k] }} <span class="num font-medium text-ink">{{ totals[k] }} phút</span>
      </span>
    </div>
  </div>
</template>
