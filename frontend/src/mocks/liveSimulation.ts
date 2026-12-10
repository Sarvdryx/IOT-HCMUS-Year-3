// Mô phỏng số liệu tư thế khi edge worker chưa gửi dữ liệu.
import { DEFAULT_THRESHOLDS } from '@/constants/iot'
import type { AlertThresholds, Keypoints, PostureReading, PostureStatus } from '@/types/iot'

// Làm tròn một chữ số thập phân.
const round1 = (n: number) => Math.round(n * 10) / 10

const BASE_KP: Keypoints = {
  head: { x: 0.5, y: 0.22 },
  neck: { x: 0.5, y: 0.36 },
  l_shoulder: { x: 0.36, y: 0.42 },
  r_shoulder: { x: 0.64, y: 0.42 },
  mid_hip: { x: 0.5, y: 0.8 },
  l_hip: { x: 0.42, y: 0.8 },
  r_hip: { x: 0.58, y: 0.8 },
}

// Sinh số liệu mô phỏng kế tiếp, thỉnh thoảng ngồi sai để thấy đủ trạng thái.
export function nextLiveReading(prev: PostureReading | null, t: AlertThresholds = DEFAULT_THRESHOLDS): PostureReading {
  const tick = Date.now() / 1000
  const slouch = Math.max(0, Math.sin(tick / 9))
  const neck = round1(8 + slouch * 22 + (Math.random() - 0.5) * 2)
  const tilt = round1(Math.sin(tick / 5) * 5 + slouch * 4)
  const back = round1(4 + slouch * 12)
  const distance = Math.round(62 - slouch * 24 + (Math.random() - 0.5) * 3)
  const brightness = Math.round(120 + Math.sin(tick / 23) * 70)
  const environment = brightness < t.brightness_min ? 'poor' : 'ok'
  const status: PostureStatus = neck > t.neck_angle_max_deg || Math.abs(tilt) > t.shoulder_tilt_max_deg ? 'bad' : 'good'
  const sitting = (prev?.sitting_seconds ?? 37 * 60) + 1
  const led = status === 'bad' || sitting > t.sitting_max_minutes * 60 ? 'red' : environment === 'poor' ? 'yellow' : 'green'

  const dx = slouch * 0.06
  const dy = (tilt / 90) * 0.5
  const kp: Keypoints = {
    head: { x: BASE_KP.head.x + dx * 1.6, y: BASE_KP.head.y + slouch * 0.05 },
    neck: { x: BASE_KP.neck.x + dx, y: BASE_KP.neck.y + slouch * 0.03 },
    l_shoulder: { x: BASE_KP.l_shoulder.x + dx * 0.6, y: BASE_KP.l_shoulder.y - dy },
    r_shoulder: { x: BASE_KP.r_shoulder.x + dx * 0.6, y: BASE_KP.r_shoulder.y + dy },
    mid_hip: BASE_KP.mid_hip,
    l_hip: BASE_KP.l_hip,
    r_hip: BASE_KP.r_hip,
  }

  return {
    ts: new Date().toISOString(),
    status,
    neck_angle_deg: neck,
    shoulder_tilt_deg: tilt,
    back_angle_deg: back,
    distance_cm: distance,
    confidence: Math.round((0.86 + Math.random() * 0.12) * 100) / 100,
    environment,
    brightness,
    sitting_seconds: sitting,
    led,
    keypoints: kp,
  }
}
