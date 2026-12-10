<!-- Khối hiển thị khi không có dữ liệu. -->
<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ icon?: string; title: string; description?: string }>(), {
  icon: 'info',
  description: undefined,
})
</script>

<template>
  <div class="flex flex-col items-center justify-center px-8 py-16 text-center">
    <div class="grid size-12 place-items-center rounded-md border border-line text-muted">
      <AppIcon :name="icon" :size="22" />
    </div>
    <p class="mt-5 text-[15px] font-semibold text-ink">{{ title }}</p>
    <p v-if="description" class="mt-2 max-w-sm text-sm leading-relaxed text-muted">{{ description }}</p>
    <div v-if="$slots.default" class="mt-6"><slot /></div>
  </div>
</template>
