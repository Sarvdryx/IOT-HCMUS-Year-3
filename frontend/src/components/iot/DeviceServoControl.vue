<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { isAxiosError } from 'axios'
import { getErrorMessage } from '@/api/http'
import { iotApi, type ServoDirection } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import type { Device } from '@/types/iot'

const props = defineProps<{ deviceId: string }>()
const angles = ref<Device['servo'] | null>(null)
const busy = ref(false)
const error = ref('')
const controller = new AbortController()
let timer: ReturnType<typeof setInterval> | undefined

const buttons = [
  { direction: 'up', icon: 'chevronUp', label: 'Ngẩng lên', position: 'col-start-2 row-start-1', axis: 'tilt_deg', limit: 0 },
  { direction: 'left', icon: 'chevronLeft', label: 'Quay trái', position: 'col-start-1 row-start-2', axis: 'pan_deg', limit: 150 },
  { direction: 'right', icon: 'chevronRight', label: 'Quay phải', position: 'col-start-3 row-start-2', axis: 'pan_deg', limit: 30 },
  { direction: 'down', icon: 'chevronDown', label: 'Cúi xuống', position: 'col-start-2 row-start-3', axis: 'tilt_deg', limit: 50 },
] as const

async function request(direction?: ServoDirection): Promise<void> {
  if (busy.value) return
  busy.value = true
  const { signal } = controller
  try {
    angles.value = direction
      ? await iotApi.moveServo(props.deviceId, direction, signal)
      : await iotApi.servoAngles(props.deviceId, signal)
    error.value = ''
  } catch (err) {
    if (signal.aborted) return
    angles.value = null
    const detail = isAxiosError(err) ? err.response?.data?.detail : undefined
    error.value = typeof detail === 'string' ? detail : getErrorMessage(err)
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  void request()
  timer = setInterval(() => void request(), 5000)
})
onUnmounted(() => {
  clearInterval(timer)
  controller.abort()
})
</script>

<template>
  <div class="flex flex-wrap items-center gap-6">
    <div class="grid grid-cols-3 grid-rows-3 gap-1" role="group" aria-label="Điều khiển hướng camera">
      <button
        v-for="button in buttons"
        :key="button.direction"
        type="button"
        class="btn-secondary size-11 p-0"
        :class="button.position"
        :aria-label="button.label"
        :title="button.label"
        :disabled="busy || !angles || angles[button.axis] === button.limit"
        @click="request(button.direction)"
      >
        <AppIcon :name="button.icon" />
      </button>
    </div>
    <dl class="grid grid-cols-[auto_auto] gap-x-3 gap-y-2 text-sm" aria-label="Góc đặt" aria-live="polite">
      <dt class="text-muted">Pan</dt>
      <dd class="num text-right">{{ angles ? `${angles.pan_deg}°` : '—' }}</dd>
      <dt class="text-muted">Tilt</dt>
      <dd class="num text-right">{{ angles ? `${angles.tilt_deg}°` : '—' }}</dd>
    </dl>
  </div>
  <p v-if="error" class="mt-4 text-sm text-alert" role="status">{{ error }}</p>
  <p v-else-if="!angles" class="mt-4 text-sm text-muted" role="status">Đang đọc góc servo…</p>
</template>
