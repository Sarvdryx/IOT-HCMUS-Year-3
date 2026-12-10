<script setup lang="ts">
/**
 * ESP32-CAM viewport with the pose skeleton overlaid in Cyber Blue (CLAUDE.md: data lines only).
 * Without a stream URL it renders a simulated silhouette. A stream URL displays
 * MJPEG directly; pausing removes the image to close the streaming connection.
 * A failed stream (edge worker restarted, Wi-Fi blip) is retried by itself: 1 s, 2 s, 4 s, then every 5 s.
 */
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { Keypoints, PostureStatus } from '@/types/iot'

const props = withDefaults(
  defineProps<{
    keypoints: Keypoints | null
    status: PostureStatus
    neckAngle: number | null
    streamUrl?: string | null
    paused?: boolean
    resolution?: string
    fps?: number
  }>(),
  { streamUrl: null, paused: false, resolution: '640×480', fps: 10 },
)

const streamFailed = ref(false)
const attempt = ref(0)              // retries since the last good start; also busts the image cache
let retryTimer: number | undefined
const RETRY_MS = [1000, 2000, 4000, 5000]

function onStreamError(): void {
  streamFailed.value = true
  window.clearTimeout(retryTimer)
  const wait = RETRY_MS[Math.min(attempt.value, RETRY_MS.length - 1)]
  retryTimer = window.setTimeout(() => {
    attempt.value += 1
    streamFailed.value = false        // mount a fresh <img>; a new error schedules the next retry
  }, wait)
}
watch(() => [props.streamUrl, props.paused], () => {
  window.clearTimeout(retryTimer)
  streamFailed.value = false
  attempt.value = 0
})
onBeforeUnmount(() => window.clearTimeout(retryTimer))

const src = computed(() => {
  if (!props.streamUrl) return null
  if (!attempt.value) return props.streamUrl
  return `${props.streamUrl}${props.streamUrl.includes('?') ? '&' : '?'}r=${attempt.value}`
})
const streamLabel = computed(() => {
  if (props.paused) return 'Tạm dừng'
  if (!props.streamUrl) return 'Mô phỏng'
  return streamFailed.value ? 'Đang kết nối lại' : 'Luồng camera'
})

const W = 640
const H = 480
const P = (p: { x: number; y: number }) => ({ x: p.x * W, y: p.y * H })
const k = computed(() => {
  if (!props.keypoints) return null
  const kp = props.keypoints
  return {
    head: P(kp.head),
    neck: P(kp.neck),
    ls: P(kp.l_shoulder),
    rs: P(kp.r_shoulder),
    hip: P(kp.mid_hip),
    lh: P(kp.l_hip),
    rh: P(kp.r_hip),
  }
})
const bones = computed(() => {
  const s = k.value
  if (!s) return []
  return [
    [s.head, s.neck],
    [s.neck, s.ls],
    [s.neck, s.rs],
    [s.neck, s.hip],
    [s.lh, s.rh],
    [s.ls, s.lh],
    [s.rs, s.rh],
  ]
})
const joints = computed(() => (k.value ? Object.values(k.value) : []))
// Plain function (not computed): re-evaluated on every render, i.e. on every new frame.
const timeNow = () => new Date().toLocaleTimeString('vi-VN')
</script>

<template>
  <div class="data-grid relative aspect-[4/3] w-full overflow-hidden rounded-md">
    <img
      v-if="src && !paused && !streamFailed"
      :key="src"
      :src="src"
      alt="Luồng camera ESP32-CAM"
      class="absolute inset-0 size-full object-contain"
      decoding="async"
      @error="onStreamError"
    />

    <svg :viewBox="`0 0 ${W} ${H}`" class="absolute inset-0 size-full" aria-hidden="true">
      <!-- simulated silhouette (only without a real stream) -->
      <g v-if="!streamUrl && k" fill="#ffffff" fill-opacity="0.06">
        <circle :cx="k.head.x" :cy="k.head.y" r="46" />
        <path :d="`M${k.ls.x - 20},${k.ls.y} Q${k.neck.x},${k.neck.y - 20} ${k.rs.x + 20},${k.rs.y} L${k.rh.x + 30},${H} L${k.lh.x - 30},${H} Z`" />
      </g>

      <!-- vertical reference through the hip: deviation of the neck from it = forward head -->
      <line v-if="k" :x1="k.hip.x" :y1="k.hip.y" :x2="k.hip.x" y2="40" stroke="#0EA5E9" stroke-opacity="0.35" stroke-width="1" />

      <g v-if="k" stroke="#0EA5E9" stroke-width="3" stroke-linecap="round">
        <line v-for="(b, i) in bones" :key="i" :x1="b[0]?.x" :y1="b[0]?.y" :x2="b[1]?.x" :y2="b[1]?.y" />
      </g>
      <g v-if="k">
        <circle v-for="(j, i) in joints" :key="i" :cx="j.x" :cy="j.y" r="7" fill="#111827" stroke="#0EA5E9" stroke-width="3" />
        <!-- neck joint carries the verdict colour -->
        <circle :cx="k.neck.x" :cy="k.neck.y" r="9" :fill="status === 'bad' ? '#DC2626' : '#059669'" stroke="#111827" stroke-width="3" />
      </g>
    </svg>

    <!-- HUD -->
    <div class="absolute inset-x-0 top-0 flex items-center justify-between px-4 py-3 text-[11px] font-medium tracking-[0.08em] text-white/80 uppercase">
      <span class="flex items-center gap-2">
        <span class="size-2 rounded-md" :class="paused || streamFailed ? 'bg-white/50' : 'animate-pulse-dot bg-alert'" />
        {{ streamLabel }}
      </span>
      <span v-if="!streamUrl" class="num">{{ resolution }} · {{ fps }} fps</span>
    </div>
    <div class="absolute inset-x-0 bottom-0 flex items-center justify-between px-4 py-3 text-[11px] text-white/80">
      <span class="num">{{ timeNow() }}</span>
      <span v-if="neckAngle !== null" class="num font-semibold text-white">Góc cổ {{ neckAngle }}°</span>
    </div>
    <div v-if="streamUrl && (paused || streamFailed)" class="absolute inset-0 grid place-items-center px-8 text-center text-sm text-white/80" role="status">
      {{ paused ? 'Camera đã tạm dừng. Bấm Tiếp tục để mở lại luồng.' : 'Mất luồng camera, đang tự kết nối lại. Nếu kéo dài, kiểm tra edge worker, Wi-Fi và cổng 81.' }}
    </div>
    <div v-else-if="!streamUrl && !k" class="absolute inset-0 grid place-items-center text-sm text-white/70">Không phát hiện người trong khung hình</div>
  </div>
</template>
