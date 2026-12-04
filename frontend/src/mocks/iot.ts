/**
 * Deterministic mock data for the UI skeleton. Same seed -> same numbers on every reload,
 * so screenshots and reviews are stable. Delete this file once real endpoints exist.
 */
import type {
  AiInferenceLog,
  AlertThresholds,
  AlertType,
  DailySummary,
  DashboardData,
  Device,
  Keypoints,
  PostureAlert,
  PostureReading,
  PostureStatus,
  StatusSegment,
  SystemOverview,
} from '@/types/iot'

function mulberry32(seed: number): () => number {
  let a = seed
  return () => {
    a |= 0
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const rand = mulberry32(20261016)
const between = (min: number, max: number, r: () => number = rand) => min + (max - min) * r()
const round1 = (n: number) => Math.round(n * 10) / 10
const iso = (d: Date) => d.toISOString()
const ymd = (d: Date) => d.toISOString().slice(0, 10)

export const DEFAULT_THRESHOLDS: AlertThresholds = {
  neck_angle_max_deg: 30,
  shoulder_tilt_max_deg: 8,
  distance_min_cm: 50,
  bad_posture_grace_seconds: 10,
  sitting_max_minutes: 45,
  brightness_min: 40,
  buzzer_enabled: true,
  buzzer_repeat_seconds: 120,
  quiet_hours: { start: '22:00', end: '07:00' },
}

export const ALERT_LABEL: Record<AlertType, string> = {
  bad_posture: 'Ngồi sai tư thế',
  long_sitting: 'Ngồi quá lâu',
  too_close: 'Ngồi quá gần',
  poor_environment: 'Môi trường kém',
  slumped: 'Nghi gục xuống bàn',
  drowsy: 'Có dấu hiệu buồn ngủ',
  device_offline: 'Thiết bị mất kết nối',
}

const ALERT_MESSAGE: Record<AlertType, string> = {
  bad_posture: 'Góc cổ vượt ngưỡng 20° liên tục',
  long_sitting: 'Ngồi liên tục quá 50 phút',
  too_close: 'Khoảng cách tới màn hình dưới 45 cm',
  poor_environment: 'Ánh sáng yếu, camera khó nhận diện',
  slumped: 'Đầu thấp hơn vai bất thường',
  drowsy: 'Gật gù nhiều lần trong một phút',
  device_offline: 'Không nhận dữ liệu trong 5 phút',
}

export function mockDevice(): Device {
  return {
    id: 'esp32cam-01',
    name: 'Bàn học — ESP32-CAM',
    owner_username: 'nguyenvana',
    status: 'online',
    firmware: 'posture-fw 0.3.1',
    ip: '192.168.1.42',
    rssi_dbm: -58,
    last_seen: iso(new Date()),
    camera: { resolution: '640×480 (VGA)', fps: 10 },
    servo: { pan_deg: 90, tilt_deg: 75 },
    led: 'green',
    buzzer_enabled: true,
    sensors: { ultrasonic: true, camera: true, led: true, buzzer: true },
  }
}

export function mockAdminDevices(): Device[] {
  const owners = ['nguyenvana', 'tranthib', 'lequangc', 'phamthid', 'hoangvane', 'admin']
  return owners.map((owner, i) => {
    const online = i % 4 !== 3
    return {
      ...mockDevice(),
      id: `esp32cam-${String(i + 1).padStart(2, '0')}`,
      name: `Thiết bị ${i + 1}`,
      owner_username: owner,
      status: online ? 'online' : 'offline',
      ip: online ? `192.168.1.${40 + i}` : null,
      rssi_dbm: online ? -50 - i * 4 : null,
      last_seen: iso(new Date(Date.now() - (online ? i * 15_000 : 3 * 3600_000 + i * 60_000))),
      firmware: i === 2 ? 'posture-fw 0.2.9' : 'posture-fw 0.3.1',
      led: online ? (i === 1 ? 'red' : 'green') : 'off',
    }
  })
}

function daySummary(date: Date, r: () => number): DailySummary {
  const good = Math.round(between(180, 330, r))
  const bad = Math.round(between(25, 120, r))
  const score = Math.round((good / (good + bad)) * 100)
  return {
    date: ymd(date),
    score,
    good_minutes: good,
    bad_minutes: bad,
    away_minutes: Math.round(between(20, 90, r)),
    alerts: Math.round(bad / 12),
    avg_neck_angle_deg: round1(between(11, 23, r)),
  }
}

export function mockHistory(days: number): DailySummary[] {
  const r = mulberry32(7)
  const out: DailySummary[] = []
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date()
    d.setDate(d.getDate() - i)
    out.push(daySummary(d, r))
  }
  return out
}

function mockTimeline(): StatusSegment[] {
  const r = mulberry32(99)
  const start = new Date()
  start.setHours(8, 0, 0, 0)
  const now = new Date()
  const segs: StatusSegment[] = []
  let t = start.getTime()
  const statuses: PostureStatus[] = ['good', 'good', 'good', 'bad', 'good', 'away']
  while (t < now.getTime()) {
    const status = statuses[Math.floor(r() * statuses.length)] ?? 'good'
    const len = (status === 'good' ? between(15, 55, r) : between(4, 18, r)) * 60_000
    const end = Math.min(t + len, now.getTime())
    segs.push({ start: iso(new Date(t)), end: iso(new Date(end)), status })
    t = end
  }
  return segs
}

export function mockAlerts(count = 24): PostureAlert[] {
  const r = mulberry32(3)
  const types: AlertType[] = ['bad_posture', 'bad_posture', 'long_sitting', 'too_close', 'poor_environment', 'device_offline']
  return Array.from({ length: count }, (_, i) => {
    const type = types[Math.floor(r() * types.length)] ?? 'bad_posture'
    return {
      id: `al-${1000 + i}`,
      ts: iso(new Date(Date.now() - i * between(25, 140, r) * 60_000)),
      type,
      message: ALERT_MESSAGE[type],
      duration_seconds: Math.round(between(30, 600, r)),
      device_id: 'esp32cam-01',
      acknowledged: i > 3,
    }
  })
}

export function mockDashboard(): DashboardData {
  const week = mockHistory(7)
  const today = week[week.length - 1] as DailySummary
  const nowHour = new Date().getHours()
  const r = mulberry32(11)
  return {
    today,
    week,
    timeline: mockTimeline(),
    hourly_neck_angle: Array.from({ length: 16 }, (_, i) => {
      const hour = i + 7
      return { hour, value: hour <= nowHour && hour >= 8 ? round1(between(10, 26, r)) : null }
    }),
    device: mockDevice(),
    recent_alerts: mockAlerts(5),
  }
}

export function mockAiLogs(count = 40): AiInferenceLog[] {
  const r = mulberry32(5)
  return Array.from({ length: count }, (_, i) => {
    const conf = round1(between(0.62, 0.99, r) * 100) / 100
    return {
      id: `inf-${50000 - i}`,
      ts: iso(new Date(Date.now() - i * 7_000)),
      device_id: `esp32cam-0${1 + Math.floor(r() * 4)}`,
      model: 'movenet-lightning-v4',
      latency_ms: Math.round(between(38, 140, r)),
      confidence: conf,
      result: conf < 0.7 ? 'away' : r() > 0.75 ? 'bad' : 'good',
    }
  })
}

export function mockOverview(): SystemOverview {
  const r = mulberry32(17)
  return {
    devices_online: 5,
    devices_total: 6,
    readings_24h: 182_430,
    alerts_24h: 64,
    avg_latency_ms: 71,
    readings_per_hour: Array.from({ length: 24 }, (_, hour) => ({
      hour,
      value: hour >= 7 && hour <= 23 ? Math.round(between(6000, 14000, r)) : Math.round(between(0, 800, r)),
    })),
  }
}

// ---------- Live stream simulation ----------
const BASE_KP: Keypoints = {
  head: { x: 0.5, y: 0.22 },
  neck: { x: 0.5, y: 0.36 },
  l_shoulder: { x: 0.36, y: 0.42 },
  r_shoulder: { x: 0.64, y: 0.42 },
  mid_hip: { x: 0.5, y: 0.8 },
  l_hip: { x: 0.42, y: 0.8 },
  r_hip: { x: 0.58, y: 0.8 },
}

/** Produce the next simulated reading. Slouches now and then so every state is visible. */
export function nextLiveReading(prev: PostureReading | null, t: AlertThresholds = DEFAULT_THRESHOLDS): PostureReading {
  const tick = Date.now() / 1000
  const slouch = Math.max(0, Math.sin(tick / 9)) // 0..1, slow cycle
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
