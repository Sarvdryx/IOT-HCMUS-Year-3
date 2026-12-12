<!-- Một dòng cài đặt: tên và mô tả bên trái, ô điều khiển bên phải, hoặc xếp dọc khi stacked. -->
<script setup lang="ts">
withDefaults(defineProps<{ label: string; help?: string; forId?: string; stacked?: boolean }>(), { help: undefined, forId: undefined, stacked: false })
</script>

<template>
  <div class="grid gap-3 py-5 first:pt-0 last:pb-0" :class="stacked ? '' : 'sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:gap-8'">
    <div class="min-w-0">
      <label v-if="forId" :for="forId" class="text-sm font-medium text-ink">{{ label }}</label>
      <p v-else class="text-sm font-medium text-ink">{{ label }}</p>
      <p v-if="help" class="mt-0.5 text-xs leading-relaxed text-muted">{{ help }}</p>
    </div>
    <div class="flex min-w-0 items-center gap-3"><slot /></div>
  </div>
</template>
