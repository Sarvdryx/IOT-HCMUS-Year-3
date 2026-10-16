<script setup lang="ts">
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'

/** State is never colour-only: every badge pairs an icon + text label with its colour. */
const props = defineProps<{
  kind: 'good' | 'bad' | 'away' | 'online' | 'offline' | 'poor' | 'ok' | 'admin' | 'user' | 'active' | 'disabled'
}>()

const map = {
  good: { text: 'Tư thế đúng', icon: 'check', cls: 'border-safe/30 text-safe' },
  bad: { text: 'Sai tư thế', icon: 'alert', cls: 'border-alert/30 text-alert' },
  away: { text: 'Vắng mặt', icon: 'user', cls: 'border-line text-muted' },
  online: { text: 'Trực tuyến', icon: 'wifi', cls: 'border-safe/30 text-safe' },
  offline: { text: 'Mất kết nối', icon: 'wifiOff', cls: 'border-alert/30 text-alert' },
  poor: { text: 'Môi trường kém', icon: 'sun', cls: 'border-ink/30 text-ink' },
  ok: { text: 'Môi trường tốt', icon: 'sun', cls: 'border-line text-muted' },
  admin: { text: 'Admin', icon: 'shield', cls: 'border-ink bg-ink text-white' },
  user: { text: 'User', icon: 'user', cls: 'border-line text-ink' },
  active: { text: 'Hoạt động', icon: 'check', cls: 'border-safe/30 text-safe' },
  disabled: { text: 'Đã khóa', icon: 'lock', cls: 'border-alert/30 text-alert' },
} as const

const cfg = computed(() => map[props.kind])
</script>

<template>
  <span class="inline-flex h-6 items-center gap-1.5 rounded-md border px-2 text-xs font-medium whitespace-nowrap" :class="cfg.cls">
    <AppIcon :name="cfg.icon" :size="13" :stroke="2" />
    <slot>{{ cfg.text }}</slot>
  </span>
</template>
