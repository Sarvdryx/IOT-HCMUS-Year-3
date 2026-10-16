<script setup lang="ts">
/**
 * Mirrors the physical RGB LED on the device.
 * Palette note (CLAUDE.md is strict): green -> Emerald, red -> Crimson. The physical "yellow"
 * state has no palette colour, so it is drawn as a hatched charcoal lamp + explicit label.
 */
import { computed } from 'vue'
import type { LedColor } from '@/types/iot'

const props = withDefaults(defineProps<{ color: LedColor; size?: 'sm' | 'lg'; showLabel?: boolean }>(), {
  size: 'sm',
  showLabel: true,
})

const META: Record<LedColor, { name: string; meaning: string }> = {
  green: { name: 'Xanh', meaning: 'Tư thế đúng' },
  red: { name: 'Đỏ', meaning: 'Ngồi sai / ngồi lâu' },
  yellow: { name: 'Vàng', meaning: 'Môi trường kém' },
  off: { name: 'Tắt', meaning: 'Không hoạt động' },
}
const meta = computed(() => META[props.color])
const lampStyle = computed(() => {
  switch (props.color) {
    case 'green':
      return { background: 'var(--color-safe)' }
    case 'red':
      return { background: 'var(--color-alert)' }
    case 'yellow':
      return {
        background:
          'repeating-linear-gradient(45deg, var(--color-ink) 0 2px, var(--color-surface) 2px 5px)',
        border: '1px solid var(--color-ink)',
      }
    default:
      return { background: 'var(--color-surface)', border: '1px solid var(--color-line)' }
  }
})
</script>

<template>
  <div class="flex items-center gap-3">
    <span
      class="shrink-0 rounded-md"
      :class="[size === 'lg' ? 'size-10' : 'size-3', color === 'red' ? 'animate-pulse-dot' : '']"
      :style="lampStyle"
      role="img"
      :aria-label="`Đèn LED: ${meta.name} — ${meta.meaning}`"
    />
    <div v-if="showLabel" class="leading-tight">
      <p class="text-sm font-medium text-ink">LED {{ meta.name }}</p>
      <p class="text-xs text-muted">{{ meta.meaning }}</p>
    </div>
  </div>
</template>
