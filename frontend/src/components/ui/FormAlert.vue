<!-- Thông báo lỗi hoặc thành công trong form. -->
<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ kind?: 'error' | 'success' | 'info' }>(), { kind: 'error' })
</script>

<template>
  <div
    :role="kind === 'error' ? 'alert' : 'status'"
    class="flex items-start gap-3 rounded-md border px-4 py-3 text-sm leading-relaxed"
    :class="{
      'animate-shake border-alert/40 text-alert': kind === 'error',
      'border-safe/40 text-ink': kind === 'success',
      'border-line text-ink': kind === 'info',
    }"
  >
    <AppIcon
      :name="kind === 'error' ? 'alert' : kind === 'success' ? 'checkCircle' : 'info'"
      :size="18"
      class="mt-0.5 shrink-0"
      :class="kind === 'success' ? 'text-safe' : kind === 'info' ? 'text-muted' : ''"
    />
    <div class="min-w-0 flex-1"><slot /></div>
  </div>
</template>
