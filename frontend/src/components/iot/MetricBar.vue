<!-- Ô số đo so với ngưỡng: tên + trạng thái, giá trị lớn, thanh có vạch ngưỡng, dòng ngưỡng + nguồn đo. -->
<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    value: number | null
    unit: string
    max: number
    threshold: number
    badWhen?: 'above' | 'below'
    // Số chữ số thập phân khi hiển thị.
    digits?: number
    // Nguồn đo, hiện nhỏ ở góc dưới phải.
    hint?: string
    // Ghi chú khi không có giá trị (ví dụ không thấy tai).
    emptyHint?: string
  }>(),
  { badWhen: 'above', digits: 0, hint: undefined, emptyHint: undefined },
)

const bad = computed(() => props.value !== null && (props.badWhen === 'above' ? props.value > props.threshold : props.value < props.threshold))
const shown = computed(() => (props.value === null ? '—' : props.value.toFixed(props.digits)))
const unitSep = computed(() => (props.unit && props.unit !== '°' && !props.unit.startsWith('/') ? ' ' : ''))
// Tỷ lệ giá trị trên thang hiển thị.
const pct = (v: number) => `${Math.min(100, Math.max(0, (v / props.max) * 100))}%`
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
      <p class="eyebrow">{{ label }}</p>
      <span v-if="value !== null" class="inline-flex shrink-0 items-center gap-1.5 text-xs font-medium" :class="bad ? 'text-alert' : 'text-safe'">
        <span class="size-1.5 rounded-md bg-current" />{{ bad ? 'Chưa ổn' : 'Ổn' }}
      </span>
    </div>

    <div class="mt-2 flex flex-wrap items-baseline justify-between gap-x-3">
      <p class="num text-2xl font-semibold tracking-tight" :class="value === null ? 'text-muted' : 'text-ink'">
        {{ shown }}<span v-if="value !== null && unit" class="text-sm font-medium text-muted">{{ unitSep }}{{ unit }}</span>
      </p>
      <p class="text-xs text-muted">
        <span class="num whitespace-nowrap">{{ badWhen === 'above' ? '≤' : '≥' }} {{ threshold }}{{ unitSep }}{{ unit }}</span>
        · {{ value === null && emptyHint ? emptyHint : hint }}
      </p>
    </div>

    <div class="relative mt-3 h-1 bg-subtle">
      <div class="absolute inset-y-0 left-0 transition-[width] duration-500" :class="bad ? 'bg-alert' : 'bg-safe'" :style="{ width: value === null ? '0%' : pct(Math.abs(value)) }" />
      <div class="absolute -top-1 -bottom-1 w-px bg-ink" :style="{ left: pct(threshold) }" :title="`Ngưỡng ${threshold}${unitSep}${unit}`" />
    </div>
  </div>
</template>
