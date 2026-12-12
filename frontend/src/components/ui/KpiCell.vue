<!-- Một chỉ số trong dải KPI: nhãn, giá trị, badge thay đổi so với kỳ trước. -->
<script setup lang="ts">
withDefaults(
  defineProps<{
    label: string
    value: string | number | null
    unit?: string
    delta?: { text: string; tone: 'safe' | 'alert' | 'neutral' } | null
    note?: string
  }>(),
  { unit: undefined, delta: null, note: undefined },
)

const TONE = { safe: 'bg-safe/10 text-safe', alert: 'bg-alert/10 text-alert', neutral: 'bg-subtle text-muted' } as const
</script>

<template>
  <div class="min-w-0 bg-surface px-8 py-7">
    <p class="truncate text-[13px] text-muted">{{ label }}</p>
    <p class="num mt-1.5 text-3xl leading-tight font-semibold tracking-tight text-ink">
      <template v-if="value !== null">{{ value }}</template>
      <span v-else class="inline-block h-8 w-16 animate-pulse bg-subtle align-middle" />
      <span v-if="unit && value !== null" class="ml-1 text-sm font-medium text-muted">{{ unit }}</span>
    </p>
    <p v-if="delta || note" class="mt-3 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
      <span v-if="delta" class="num inline-flex h-5 items-center rounded-md px-1.5 text-[11px] font-medium" :class="TONE[delta.tone]">{{ delta.text }}</span>
      <span v-if="note" class="text-xs text-muted">{{ note }}</span>
    </p>
  </div>
</template>
