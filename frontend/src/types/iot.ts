/**
 * Data shapes for the IoT side of the system, derived from the team's hardware list:
 *
 *   ESP32-CAM ............ camera stream + Wi-Fi; frames go to the server for pose estimation
 *   Pan-Tilt + 2x SG90 .... pan (horizontal) / tilt (vertical) servos aiming the camera, 0–180°
 *   Ultrasonic sensor ..... distance from the user to the desk/screen (cm)
 *   RGB LED module ........ green = posture OK, red = bad posture / sat too long, yellow = poor environment
 *   Buzzer ................ audible reminder
 *   Arduino UNO ........... used only to flash the ESP32-CAM (not an online device)
 *
 * These types are the contract the future backend endpoints (devices, posture_readings,
 * alerts, thresholds) must return. Pages read them through src/api/iot.ts, which currently
 * serves mock data (src/mocks/iot.ts) — swap the implementation, keep the types.
 */

export type PostureStatus = 'good' | 'bad' | 'away'
export type EnvironmentStatus = 'ok' | 'poor'
export type LedColor = 'green' | 'red' | 'yellow' | 'off'
export type ConnectionStatus = 'online' | 'offline'

/** One processed frame / measurement from a device. */
export interface PostureReading {
  ts: string // ISO timestamp
  status: PostureStatus
  /** Forward-head angle: ear vs. shoulder line from vertical (°). Lower is better. */
  neck_angle_deg: number
  /** Shoulder line tilt from horizontal (°). 0 = level. */
  shoulder_tilt_deg: number
  /** Trunk lean from vertical (°). */
  back_angle_deg: number
  /** Ultrasonic distance user ↔ sensor (cm). */
  distance_cm: number
  /** Pose-estimation confidence 0–1. */
  confidence: number
  environment: EnvironmentStatus
  /** Mean scene brightness from the camera 0–255 (drives `environment`). */
  brightness: number
  /** Continuous seated time in the current session (s). */
  sitting_seconds: number
  led: LedColor
  /** 2D keypoints (normalised 0–1) for the skeleton overlay. */
  keypoints: Keypoints
}

export interface Point {
  x: number
  y: number
}

export interface Keypoints {
  head: Point
  neck: Point
  l_shoulder: Point
  r_shoulder: Point
  mid_hip: Point
  l_hip: Point
  r_hip: Point
}

export interface Device {
  id: string
  name: string
  owner_username: string
  status: ConnectionStatus
  firmware: string
  ip: string | null
  rssi_dbm: number | null // Wi-Fi signal
  last_seen: string
  camera: { resolution: string; fps: number }
  servo: { pan_deg: number; tilt_deg: number }
  led: LedColor
  buzzer_enabled: boolean
  sensors: { ultrasonic: boolean; camera: boolean; led: boolean; buzzer: boolean }
}

export type AlertType = 'bad_posture' | 'long_sitting' | 'too_close' | 'poor_environment' | 'device_offline'

export interface PostureAlert {
  id: string
  ts: string
  type: AlertType
  message: string
  duration_seconds: number
  device_id: string
  acknowledged: boolean
}

/** Aggregate for one calendar day. */
export interface DailySummary {
  date: string // YYYY-MM-DD
  score: number // 0–100
  good_minutes: number
  bad_minutes: number
  away_minutes: number
  alerts: number
  avg_neck_angle_deg: number
}

/** A contiguous run of one status, for the timeline strip. */
export interface StatusSegment {
  start: string
  end: string
  status: PostureStatus
}

export interface DashboardData {
  today: DailySummary
  week: DailySummary[]
  timeline: StatusSegment[]
  hourly_neck_angle: { hour: number; value: number | null }[]
  device: Device | null
  recent_alerts: PostureAlert[]
}

/** Admin-tunable thresholds (defaults; per-user overrides later). */
export interface AlertThresholds {
  neck_angle_max_deg: number
  shoulder_tilt_max_deg: number
  distance_min_cm: number
  bad_posture_grace_seconds: number
  sitting_max_minutes: number
  brightness_min: number
  buzzer_enabled: boolean
  buzzer_repeat_seconds: number
  quiet_hours: { start: string; end: string } | null
}

export interface AiInferenceLog {
  id: string
  ts: string
  device_id: string
  model: string
  latency_ms: number
  confidence: number
  result: PostureStatus
}

export interface SystemOverview {
  devices_online: number
  devices_total: number
  readings_24h: number
  alerts_24h: number
  avg_latency_ms: number
  readings_per_hour: { hour: number; value: number }[]
}
