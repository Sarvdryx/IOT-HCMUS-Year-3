<!-- Vương miện vàng đánh dấu ngày tốt nhất: viền trắng để nổi trên mọi màu nền ô. Hình dựa theo icon crown của Lucide (ISC). -->
<script setup lang="ts">
withDefaults(defineProps<{ size?: number }>(), { size: 20 })

const D = 'M11.56 3.27a.5.5 0 0 1 .88 0l2.95 5.6a1 1 0 0 0 1.52.3l4.27-3.67a.5.5 0 0 1 .8.52l-2.83 10.25a1 1 0 0 1-.96.73H5.81a1 1 0 0 1-.96-.73L2.02 6.02a.5.5 0 0 1 .8-.52l4.27 3.67a1 1 0 0 0 1.52-.3l2.95-5.6Z'
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" aria-hidden="true" class="overflow-visible">
    <path :d="D" fill="none" stroke="#ffffff" stroke-width="4" stroke-linejoin="round" />
    <path d="M5 20.5h14" stroke="#ffffff" stroke-width="5" stroke-linecap="round" />
    <path :d="D" fill="#fbbf24" stroke="#b45309" stroke-width="1.5" stroke-linejoin="round" />
    <path d="M5 20.5h14" stroke="#b45309" stroke-width="2.5" stroke-linecap="round" />
  </svg>
</template>
