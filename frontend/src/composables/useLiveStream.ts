import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { liveApi, type EdgePoint, type EdgeState } from '@/api/live'
import { DEFAULT_THRESHOLDS } from '@/constants/iot'
import { nextLiveReading } from '@/mocks/iot'
import type { Keypoints, PostureReading, PostureStatus } from '@/types/iot'

const POLL_MS = 250
/** A state older than this means the edge worker stopped: fall back to the simulation. */
const STALE_S = 3
/** Keep showing the relay video this long after the state went stale: a short hiccup of the
 *  state POST must not tear down (and reopen) the video connection. */
const RELAY_HOLD_MS = 15_000

/**
 * Live posture readings.
 *  - Polls GET /live/state (pushed by the edge AI worker, edge/scripts/live_posture.py --post).
 *  - When there is no fresh AI state, keeps the old browser simulation so the page still works.
 * `source` tells which one is shown; consumers don't change.
 */
export function useLiveStream(opts: { historySize?: number } = {}) {
  const size = opts.historySize ?? 60
  const reading = shallowRef<PostureReading | null>(null)
  const history = shallowRef<PostureReading[]>([])
  const paused = ref(false)
  const connected = ref(false)
  const source = ref<'ai' | 'mock'>('mock')
  /** The live device behind the AI state (null = none online). */
  const device = ref<{ id: string; name: string; owned: boolean } | null>(null)
  /** Port where the edge worker re-serves the camera on the backend host (null = no relay). */
  const relayPort = ref<number | null>(null)
  let pollTimer: number | undefined
  let mockTimer: number | undefined
  let lastHistoryAt = 0
  let sittingOffset = 0
  let controller: AbortController | null = null
  let relaySeenAt = 0
  let disposed = false

  function push(next: PostureReading): void {
    reading.value = next
    const now = Date.now()
    if (now - lastHistoryAt >= 1000) {          // chart: one point per second
      lastHistoryAt = now
      history.value = [...history.value.slice(-(size - 1)), next]
    }
  }

  function mockTick(): void {
    if (paused.value || source.value === 'ai') return
    const prev = reading.value?.source === 'mock' ? reading.value : null
    push({ ...nextLiveReading(prev, DEFAULT_THRESHOLDS), source: 'mock' })
  }

  async function poll(): Promise<void> {
    if (disposed) return
    if (!paused.value) {
      controller = new AbortController()
      try {
        const res = await liveApi.state(controller.signal)
        const fresh = res.state && res.age_s !== null && res.age_s < STALE_S
        device.value = fresh && res.device_id ? { id: res.device_id, name: res.device_name ?? '', owned: res.owned_by_me } : null
        const port = fresh ? res.state?.relay_port ?? null : null
        if (port) {
          relayPort.value = port
          relaySeenAt = Date.now()
        } else if (fresh || Date.now() - relaySeenAt > RELAY_HOLD_MS) {
          relayPort.value = null          // worker runs without relay, or has been gone for a while
        }
        if (fresh && res.state) {
          if (source.value !== 'ai') history.value = []
          source.value = 'ai'
          push(fromEdge(res.state, res.age_s ?? 0, sittingOffset))
        } else {
          source.value = 'mock'
        }
      } catch {
        source.value = 'mock'
        if (Date.now() - relaySeenAt > RELAY_HOLD_MS) relayPort.value = null
      }
      connected.value = true
    }
    if (!disposed) pollTimer = window.setTimeout(poll, POLL_MS)
  }

  onMounted(() => {
    mockTick()
    mockTimer = window.setInterval(mockTick, 1000)
    void poll()
  })
  onBeforeUnmount(() => {
    disposed = true
    window.clearTimeout(pollTimer)
    window.clearInterval(mockTimer)
    controller?.abort()
    connected.value = false
  })

  function resetSession(): void {
    if (!reading.value) return
    // AI: the worker owns the timer, so subtract an offset on our side (display only)
    if (source.value === 'ai') sittingOffset += reading.value.sitting_seconds
    reading.value = { ...reading.value, sitting_seconds: 0 }
  }

  return { reading, history, paused, connected, source, device, relayPort, resetSession }
}

// ------------------------------------------------------------------ mapping
function mid(a: EdgePoint, b: EdgePoint): { x: number; y: number } {
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }
}

function toKeypoints(kp: Record<string, EdgePoint>): Keypoints | null {
  const nose = kp.nose
  const ls = kp.l_shoulder
  const rs = kp.r_shoulder
  if (!nose || !ls || !rs) return null
  const neck = mid(ls, rs)
  // hips are often below a desk camera's frame: fall back to a point under the shoulders
  const width = Math.abs(ls.x - rs.x)
  const lh = kp.l_hip ?? { x: ls.x, y: ls.y + width * 1.4, v: 0 }
  const rh = kp.r_hip ?? { x: rs.x, y: rs.y + width * 1.4, v: 0 }
  return {
    head: { x: nose.x, y: nose.y },
    neck,
    l_shoulder: { x: ls.x, y: ls.y },
    r_shoulder: { x: rs.x, y: rs.y },
    mid_hip: mid(lh, rh),
    l_hip: { x: lh.x, y: lh.y },
    r_hip: { x: rh.x, y: rh.y },
  }
}

function toStatus(s: EdgeState['status']): PostureStatus {
  if (s === 'bad' || s === 'slumped') return 'bad'
  if (s === 'good') return 'good'
  return 'away'
}

function fromEdge(s: EdgeState, ageS: number, sittingOffset: number): PostureReading {
  return {
    ts: new Date().toISOString(),
    status: toStatus(s.status),
    neck_angle_deg: s.neck_angle_deg ?? 0,
    shoulder_tilt_deg: s.shoulder_tilt_deg ?? 0,
    back_angle_deg: 0,
    distance_cm: s.distance_cm,
    confidence: s.confidence,
    environment: s.led === 'yellow' ? 'poor' : 'ok',
    brightness: Math.round(s.brightness),
    sitting_seconds: Math.max(0, Math.round(s.sitting_s - sittingOffset)),
    led: s.led,
    keypoints: s.status === 'no_person' ? null : toKeypoints(s.keypoints),
    source: 'ai',
    ai: {
      status: s.status,
      nose_rel: s.nose_rel,
      nose_limit: s.nose_limit,
      neck_limit_deg: s.neck_limit_deg,
      ear_in_frame: s.ear_in_frame,
      close_up: s.close_up ?? false,
      calibrated: s.calibrated,
      buzzer: s.buzzer,
      active_alerts: s.active_alerts,
      fps: s.fps,
      camera_fps: s.camera_fps ?? 0,
      inference_ms: s.inference_ms,
      truth_label: s.truth_label,
      age_s: ageS,
    },
  }
}
