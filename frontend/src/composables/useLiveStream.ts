// Dữ liệu trang Live: đọc trạng thái AI mới nhất của thiết bị từ backend.
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { liveApi, type EdgePoint, type EdgeState } from '@/api/live'
import { useAuthStore } from '@/stores/auth'
import type { Keypoints, PostureReading, PostureStatus } from '@/types/iot'
import { readLocalPreference, writeLocalPreference } from '@/utils/localPreference'

const POLL_MS = 250
const STALE_S = 3
const RELAY_HOLD_MS = 15_000

// Cung cấp số liệu trực tiếp, lịch sử ngắn và cổng relay video.
export function useLiveStream(opts: { historySize?: number } = {}) {
  const size = opts.historySize ?? 60
  const pauseKey = `aiot:live:paused:${useAuthStore().user?.uuid ?? 'guest'}`
  const reading = shallowRef<PostureReading | null>(null)
  const history = shallowRef<PostureReading[]>([])
  const paused = ref(readLocalPreference(pauseKey) === true)
  const connected = ref(false)
  const live = ref(false)
  const device = ref<{ id: string; name: string; owned: boolean } | null>(null)
  const relayPort = ref<number | null>(null)
  let pollTimer: number | undefined
  let lastHistoryAt = 0
  let controller: AbortController | null = null
  let relaySeenAt = 0
  let lastOkAt = 0
  let disposed = false

  watch(paused, (value) => {
    writeLocalPreference(pauseKey, value)
    if (value) controller?.abort()
  }, { flush: 'sync' })

  // Thêm số liệu mới vào lịch sử.
  function push(next: PostureReading): void {
    reading.value = next
    const now = Date.now()
    if (now - lastHistoryAt >= 1000) {
      lastHistoryAt = now
      history.value = [...history.value.slice(-(size - 1)), next]
    }
  }

  // Xóa số liệu khi thiết bị ngừng gửi dữ liệu.
  function goOffline(): void {
    live.value = false
    reading.value = null
  }

  // Đọc trạng thái AI mới nhất từ backend.
  async function readLatest(): Promise<void> {
    const request = new AbortController()
    controller = request
    try {
      const res = await liveApi.state(request.signal)
      if (request.signal.aborted) return
      const fresh = res.state && res.age_s !== null && res.age_s < STALE_S
      device.value = fresh && res.device_id ? { id: res.device_id, name: res.device_name ?? '', owned: res.owned_by_me } : null
      const port = fresh ? res.state?.relay_port ?? null : null
      if (port) {
        relayPort.value = port
        relaySeenAt = Date.now()
      } else if (fresh || Date.now() - relaySeenAt > RELAY_HOLD_MS) {
        relayPort.value = null
      }
      if (fresh && res.state) {
        if (!live.value) history.value = []
        live.value = true
        lastOkAt = Date.now()
        push(fromEdge(res.state, res.age_s ?? 0))
      } else {
        goOffline()
      }
    } catch {
      if (request.signal.aborted) return
      // Lỗi mạng thoáng qua thì giữ số liệu cũ, chỉ coi là mất kết nối khi quá STALE_S giây không đọc được.
      if (Date.now() - lastOkAt > STALE_S * 1000) goOffline()
      if (Date.now() - relaySeenAt > RELAY_HOLD_MS) relayPort.value = null
    }
    connected.value = true
  }

  async function poll(): Promise<void> {
    if (disposed) return
    if (!paused.value) await readLatest()
    if (!disposed) pollTimer = window.setTimeout(poll, POLL_MS)
  }

  onMounted(() => {
    void poll()
  })
  onBeforeUnmount(() => {
    disposed = true
    window.clearTimeout(pollTimer)
    controller?.abort()
    connected.value = false
  })

  return { reading, history, paused, connected, live, device, relayPort }
}

// Trung điểm của hai điểm.
function mid(a: EdgePoint, b: EdgePoint): { x: number; y: number } {
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }
}

// Đổi điểm mốc AI sang khung xương để vẽ.
function toKeypoints(kp: Record<string, EdgePoint>): Keypoints | null {
  const nose = kp.nose
  const ls = kp.l_shoulder
  const rs = kp.r_shoulder
  if (!nose || !ls || !rs) return null
  const neck = mid(ls, rs)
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

// Đổi trạng thái AI sang trạng thái hiển thị.
function toStatus(s: EdgeState['status']): PostureStatus {
  if (s === 'bad' || s === 'slumped') return 'bad'
  if (s === 'good') return 'good'
  return 'away'
}

// Đổi trạng thái AI sang số liệu hiển thị.
function fromEdge(s: EdgeState, ageS: number): PostureReading {
  return {
    ts: new Date().toISOString(),
    status: toStatus(s.status),
    neck_angle_deg: s.neck_angle_deg ?? 0,
    shoulder_tilt_deg: s.shoulder_tilt_deg ?? 0,
    back_angle_deg: 0,
    distance_cm: s.distance_cm,
    confidence: s.confidence,
    environment: s.active_alerts.includes('poor_environment') ? 'poor' : 'ok',
    brightness: Math.round(s.brightness),
    led: s.led,
    keypoints: s.status === 'no_person' ? null : toKeypoints(s.keypoints),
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
