<!-- Khung chứa robot 3D trên trang chủ. three.js chỉ được tải khi component hiện ra. -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const host = ref<HTMLDivElement | null>(null)
const failed = ref(false)
let dispose: (() => void) | null = null
let alive = true

onMounted(async () => {
  try {
    const { mountRobot } = await import('./robotScene')
    if (alive && host.value) dispose = mountRobot(host.value)
  } catch {
    failed.value = true
  }
})
onBeforeUnmount(() => {
  alive = false
  dispose?.()
})
</script>

<template>
  <div class="relative h-full w-full">
    <div ref="host" class="absolute inset-0" role="img" aria-label="Thiết bị PostureAI: hộp nhựa, breadboard trên nắp, servo pan-tilt đỡ tấm bìa gắn ESP32-CAM và cảm biến siêu âm" />
    <p v-if="failed" class="absolute inset-0 grid place-items-center text-sm text-muted">Trình duyệt không hỗ trợ WebGL</p>
  </div>
</template>
