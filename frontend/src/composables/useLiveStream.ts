import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { DEFAULT_THRESHOLDS, nextLiveReading } from '@/mocks/iot'
import type { PostureReading } from '@/types/iot'

/**
 * Live posture readings. Currently simulated at 1 Hz.
 * Real implementation: open `new WebSocket('/api/v1/ws/devices/{id}')` here and push
 * each message into `reading` / `history` — consumers don't change.
 */
export function useLiveStream(opts: { historySize?: number } = {}) {
  const size = opts.historySize ?? 60
  const reading = shallowRef<PostureReading | null>(null)
  const history = shallowRef<PostureReading[]>([])
  const paused = ref(false)
  const connected = ref(false)
  let timer: number | undefined

  function tick(): void {
    if (paused.value) return
    const next = nextLiveReading(reading.value, DEFAULT_THRESHOLDS)
    reading.value = next
    history.value = [...history.value.slice(-(size - 1)), next]
  }

  onMounted(() => {
    connected.value = true
    tick()
    timer = window.setInterval(tick, 1000)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    connected.value = false
  })

  function resetSession(): void {
    if (reading.value) reading.value = { ...reading.value, sitting_seconds: 0 }
  }

  return { reading, history, paused, connected, resetSession }
}
