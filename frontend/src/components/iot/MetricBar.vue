<script setup lang="ts">
/**
 * A live measurement against its threshold: value, unit, and a 0..max track with the
 * threshold tick. Colour of the fill = verdict; the verdict is also written as text.
 */
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    value: number | null
    unit: string
    max: number
    threshold: number
    /** 'above' = bad when value > threshold (angles); 'below' = bad when value < threshold (distance). */
    badWhen?: 'above' | 'below'
    hint?: string
  }>(),
  { badWhen: 'above', hint: undefined },
)

const bad = computed(() => props.value !== null && (props.badWhen === 'above' ? props.value > props.threshold : props.value < props.threshold))
const pct = (v: number) => `${Math.min(100, Math.max(0, (v / props.max) * 100))}%`
</script>

<template>
  <div>
    <div class="flex items-baseline justify-between gap-3">
      <p class="eyebrow">{{ label }}</p>
      <p class="text-xs font-medium" :class="bad ? 'text-alert' : 'text-safe'">{{ value === null ? '—' : bad ? 'Vượt ngưỡng' : 'Trong ngưỡng' }}</p>
    </div>
    <p class="num mt-3 text-2xl font-semibold tracking-tight text-ink">
      {{ value ?? '—' }}<span class="ml-1 text-sm font-medium text-muted">{{ unit }}</span>
    </p>
    <div class="relative mt-4 h-1.5 bg-subtle">
      <div class="absolute inset-y-0 left-0 transition-[width] duration-500" :class="bad ? 'bg-alert' : 'bg-safe'" :style="{ width: value === null ? '0%' : pct(Math.abs(value)) }" />
      <div class="absolute -top-1 -bottom-1 w-px bg-ink" :style="{ left: pct(threshold) }" :title="`Ngưỡng ${threshold}${unit}`" />
    </div>
    <p class="mt-2 text-xs text-muted">
      Ngưỡng {{ badWhen === 'above' ? '≤' : '≥' }} <span class="num">{{ threshold }}{{ unit }}</span><template v-if="hint"> · {{ hint }}</template>
    </p>
  </div>
</template>
