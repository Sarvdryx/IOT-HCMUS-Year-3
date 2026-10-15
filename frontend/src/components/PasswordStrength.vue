<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ password: string }>()

const checks = computed(() => [
  { label: '≥ 8 ký tự', ok: props.password.length >= 8 },
  { label: 'Có chữ cái', ok: /[A-Za-z]/.test(props.password) },
  { label: 'Có chữ số', ok: /\d/.test(props.password) },
  { label: 'Chữ hoa + ký tự đặc biệt', ok: /[A-Z]/.test(props.password) && /[^A-Za-z0-9]/.test(props.password) },
])

const score = computed(() => checks.value.filter((c) => c.ok).length)
const levels = [
  { text: 'Rất yếu', bar: 'bg-rose-500', fg: 'text-rose-600' },
  { text: 'Yếu', bar: 'bg-orange-500', fg: 'text-orange-600' },
  { text: 'Trung bình', bar: 'bg-amber-400', fg: 'text-amber-600' },
  { text: 'Tốt', bar: 'bg-lime-500', fg: 'text-lime-600' },
  { text: 'Rất mạnh', bar: 'bg-emerald-500', fg: 'text-emerald-600' },
] as const
const level = computed(() => levels[score.value] ?? levels[0])
</script>

<template>
  <div v-if="password" class="space-y-2 pt-1">
    <div class="flex items-center gap-1.5">
      <span
        v-for="i in 4"
        :key="i"
        class="h-1.5 flex-1 rounded-full transition-colors duration-300"
        :class="i <= score ? level.bar : 'bg-slate-200'"
      />
      <span class="ml-2 w-16 text-right text-xs font-semibold" :class="level.fg">{{ level.text }}</span>
    </div>
    <ul class="flex flex-wrap gap-x-3 gap-y-1">
      <li
        v-for="c in checks"
        :key="c.label"
        class="text-xs transition-colors"
        :class="c.ok ? 'text-emerald-600' : 'text-slate-400'"
      >
        {{ c.ok ? '✓' : '○' }} {{ c.label }}
      </li>
    </ul>
  </div>
</template>
