<script setup lang="ts">
/**
 * Pan / tilt of the ESP32-CAM (firmware POST /servo through the backend).
 * Sliders set the angle directly (large moves in one gesture, sent while dragging at most
 * every SEND_EVERY_MS); the arrow pad nudges one firmware step for fine aiming.
 * Pan: a larger angle turns the camera to the LEFT, so its slider runs right-to-left.
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { isAxiosError } from 'axios'
import { getErrorMessage } from '@/api/http'
import { iotApi, type ServoDirection } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import type { Device } from '@/types/iot'

const props = defineProps<{ deviceId: string }>()

const PAN = { min: 30, max: 150, center: 90 }
const TILT = { min: 0, max: 50, center: 10 }
const SEND_EVERY_MS = 300

const angles = ref<Device['servo'] | null>(null)
const pan = ref(PAN.center)       // slider positions (follow the device unless being dragged)
const tilt = ref(TILT.center)
const dragging = ref(false)
const busy = ref(false)
const error = ref('')
const controller = new AbortController()
let timer: ReturnType<typeof setInterval> | undefined
let pending: Partial<Device['servo']> | null = null
let lastSent = 0
let flushTimer: ReturnType<typeof setTimeout> | undefined

const ready = computed(() => angles.value !== null)

function show(next: Device['servo']): void {
  angles.value = next
  if (!dragging.value) {
    pan.value = next.pan_deg
    tilt.value = next.tilt_deg
  }
  error.value = ''
}

function fail(err: unknown): void {
  if (controller.signal.aborted) return
  const detail = isAxiosError(err) ? err.response?.data?.detail : undefined
  error.value = typeof detail === 'string' ? detail : getErrorMessage(err)
}

async function read(): Promise<void> {
  if (busy.value || dragging.value) return
  busy.value = true
  try {
    show(await iotApi.servoAngles(props.deviceId, controller.signal))
  } catch (err) {
    angles.value = null
    fail(err)
  } finally {
    busy.value = false
  }
}

async function nudge(direction: ServoDirection): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    show(await iotApi.moveServo(props.deviceId, direction, controller.signal))
  } catch (err) {
    fail(err)
  } finally {
    busy.value = false
  }
}

/** Send the latest slider position; while a request is in flight the newest one waits. */
async function flush(): Promise<void> {
  clearTimeout(flushTimer)
  if (!pending) return
  if (busy.value) {
    flushTimer = setTimeout(() => void flush(), 50)
    return
  }
  const wait = lastSent + SEND_EVERY_MS - Date.now()
  if (wait > 0) {
    flushTimer = setTimeout(() => void flush(), wait)
    return
  }
  const target = pending
  pending = null
  lastSent = Date.now()
  busy.value = true
  try {
    show(await iotApi.setServo(props.deviceId, target, controller.signal))
  } catch (err) {
    fail(err)
  } finally {
    busy.value = false
  }
}

function slide(axis: 'pan_deg' | 'tilt_deg'): void {
  dragging.value = true
  pending = { ...pending, [axis]: axis === 'pan_deg' ? pan.value : tilt.value }
  void flush()
}

function release(): void {
  dragging.value = false
  void flush()
}

function center(): void {
  pan.value = PAN.center
  tilt.value = TILT.center
  pending = { pan_deg: PAN.center, tilt_deg: TILT.center }
  void flush()
}

const pads = [
  { direction: 'up', icon: 'chevronUp', label: 'Ngẩng lên một nấc', position: 'col-start-2 row-start-1', axis: 'tilt_deg', limit: TILT.min },
  { direction: 'left', icon: 'chevronLeft', label: 'Quay trái một nấc', position: 'col-start-1 row-start-2', axis: 'pan_deg', limit: PAN.max },
  { direction: 'right', icon: 'chevronRight', label: 'Quay phải một nấc', position: 'col-start-3 row-start-2', axis: 'pan_deg', limit: PAN.min },
  { direction: 'down', icon: 'chevronDown', label: 'Cúi xuống một nấc', position: 'col-start-2 row-start-3', axis: 'tilt_deg', limit: TILT.max },
] as const

onMounted(() => {
  void read()
  timer = setInterval(() => void read(), 5000)
})
onUnmounted(() => {
  clearInterval(timer)
  clearTimeout(flushTimer)
  controller.abort()
})
</script>

<template>
  <div class="space-y-6">
    <div>
      <div class="mb-2 flex items-baseline justify-between text-sm">
        <label for="servo-pan" class="font-medium text-ink">Quay ngang</label>
        <span class="num text-muted">{{ pan }}°</span>
      </div>
      <input
        id="servo-pan"
        v-model.number="pan"
        type="range"
        :min="PAN.min"
        :max="PAN.max"
        step="1"
        dir="rtl"
        class="servo-range"
        :disabled="!ready"
        aria-label="Góc quay ngang (pan)"
        @input="slide('pan_deg')"
        @change="release"
      />
      <div class="mt-1 flex justify-between text-xs text-muted"><span>Trái</span><span>Phải</span></div>
    </div>

    <div>
      <div class="mb-2 flex items-baseline justify-between text-sm">
        <label for="servo-tilt" class="font-medium text-ink">Nghiêng</label>
        <span class="num text-muted">{{ tilt }}°</span>
      </div>
      <input
        id="servo-tilt"
        v-model.number="tilt"
        type="range"
        :min="TILT.min"
        :max="TILT.max"
        step="1"
        class="servo-range"
        :disabled="!ready"
        aria-label="Góc nghiêng (tilt)"
        @input="slide('tilt_deg')"
        @change="release"
      />
      <div class="mt-1 flex justify-between text-xs text-muted"><span>Ngẩng lên</span><span>Cúi xuống</span></div>
    </div>

    <div class="flex items-center justify-between gap-6">
      <div class="grid grid-cols-3 grid-rows-3 gap-1" role="group" aria-label="Chỉnh tinh từng nấc">
        <button
          v-for="p in pads"
          :key="p.direction"
          type="button"
          class="btn-secondary size-9 p-0"
          :class="p.position"
          :aria-label="p.label"
          :title="p.label"
          :disabled="busy || !angles || angles[p.axis] === p.limit"
          @click="nudge(p.direction)"
        >
          <AppIcon :name="p.icon" :size="16" />
        </button>
      </div>
      <button type="button" class="btn-secondary" :disabled="!ready" @click="center">Về giữa</button>
    </div>

    <p v-if="error" class="text-sm text-alert" role="status">{{ error }}</p>
    <p v-else-if="!ready" class="text-sm text-muted" role="status">Đang đọc góc servo…</p>
  </div>
</template>

<style scoped>
.servo-range {
  width: 100%;
  accent-color: var(--color-ink);
  cursor: pointer;
}
.servo-range:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
</style>
