<!-- Khối giữ chỗ khi đang tải. -->
<script setup lang="ts">
withDefaults(defineProps<{ height?: string; lines?: number }>(), { height: '1rem', lines: 1 })
</script>

<template>
  <div class="space-y-3" aria-hidden="true">
    <div v-for="i in lines" :key="i" class="animate-pulse bg-subtle" :style="{ height, width: i === lines && lines > 1 ? '60%' : '100%' }" />
  </div>
</template>
