<script setup lang="ts">
/** Headline number. `tone` colours only the small indicator, never the number itself. */
withDefaults(
  defineProps<{
    label: string
    value: string | number | null
    unit?: string
    caption?: string
    tone?: 'neutral' | 'safe' | 'alert'
  }>(),
  { unit: undefined, caption: undefined, tone: 'neutral' },
)
</script>

<template>
  <div class="p-8">
    <p class="eyebrow flex items-center gap-2">
      <span v-if="tone !== 'neutral'" class="size-2 rounded-md" :class="tone === 'safe' ? 'bg-safe' : 'bg-alert'" />
      {{ label }}
    </p>
    <p class="num mt-4 text-3xl font-semibold tracking-tight text-ink">
      <template v-if="value !== null">{{ value }}</template>
      <span v-else class="inline-block h-8 w-20 animate-pulse bg-subtle align-middle" />
      <span v-if="unit && value !== null" class="ml-1 text-base font-medium text-muted">{{ unit }}</span>
    </p>
    <p v-if="caption" class="mt-2 text-[13px] text-muted">{{ caption }}</p>
  </div>
</template>
