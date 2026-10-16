<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ password: string }>()

const checks = computed(() => [
  { label: '8+ ký tự', ok: props.password.length >= 8 },
  { label: 'Chữ cái', ok: /[A-Za-z]/.test(props.password) },
  { label: 'Chữ số', ok: /\d/.test(props.password) },
  { label: 'Hoa + ký tự đặc biệt', ok: /[A-Z]/.test(props.password) && /[^A-Za-z0-9]/.test(props.password) },
])
const score = computed(() => checks.value.filter((c) => c.ok).length)
// The first three checks are the server's requirements; the 4th is a recommendation.
const meetsPolicy = computed(() => checks.value.slice(0, 3).every((c) => c.ok))
const label = computed(() => (!meetsPolicy.value ? 'Chưa đạt' : score.value === 4 ? 'Mạnh' : 'Đạt'))
</script>

<template>
  <div v-if="password" class="space-y-2 pt-1" aria-live="polite">
    <div class="flex items-center gap-1">
      <span
        v-for="i in 4"
        :key="i"
        class="h-1 flex-1 transition-colors duration-200"
        :class="i <= score ? (meetsPolicy ? 'bg-safe' : 'bg-alert') : 'bg-line'"
      />
      <span class="ml-3 w-16 text-right text-xs font-medium" :class="meetsPolicy ? 'text-safe' : 'text-alert'">{{ label }}</span>
    </div>
    <ul class="flex flex-wrap gap-x-4 gap-y-1">
      <li v-for="c in checks" :key="c.label" class="text-xs" :class="c.ok ? 'text-ink' : 'text-muted'">
        <span :class="c.ok ? 'text-safe' : 'text-muted'">{{ c.ok ? '✓' : '·' }}</span> {{ c.label }}
      </li>
    </ul>
  </div>
</template>
