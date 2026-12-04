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
  /** Ultrasonic distance user ↔ sensor (cm); null when no sensor reading. */
  distance_cm: number | null
  /** Pose-estimation confidence 0–1. */
  confidence: number
  environment: EnvironmentStatus
  /** Mean scene brightness from the camera 0–255 (drives `environment`). */
  brightness: number
  /** Continuous seated time in the current session (s). */
  sitting_seconds: number
  led: LedColor
  /** 2D keypoints (normalised 0–1) for the skeleton overlay; null when nobody is detected. */
  keypoints: Keypoints | null
  /** 'ai' = pushed by the edge AI worker, 'mock' = simulated in the browser. */
  source?: 'ai' | 'mock'
  /** Extra fields from the edge AI (only when source = 'ai'). */
  ai?: AiExtras
}

export type AiStatus = 'good' | 'bad' | 'slumped' | 'no_person' | 'unknown'

export interface AiExtras {
  status: AiStatus
  /** Nose height vs. shoulder line in shoulder widths (> 0: nose below shoulders). */
  nose_rel: number | null
  nose_limit: number | null
  neck_limit_deg: number | null
  ear_in_frame: boolean
  calibrated: boolean
  buzzer: 'off' | 'beep' | 'continuous'
  active_alerts: string[]
  fps: number
  inference_ms: number
  /** Ground-truth label of the replayed video (fake ESP32 only). */
  truth_label: string
  age_s: number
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
  /** Not owned by anyone yet: the signed-in user can claim it. */
  claimable?: boolean
  owned_by_me?: boolean
}

export type AlertType =
  | 'bad_posture'
  | 'long_sitting'
  | 'too_close'
  | 'poor_environment'
  | 'slumped'
  | 'drowsy'
  | 'device_offline'

export interface PostureAlert {
  id: string
  ts: string
  type: AlertType
  message: string
  duration_seconds: number
  device_id: string
  acknowledged: boolean
  /** Emergency notification sent (slumped longer than the SOS threshold). */
  sos_sent?: boolean
}

/** Per-user monitoring settings (GET/PUT /settings/monitoring), report table tab:nguong. */
export interface MonitorSettings {
  neck_max_deg: number
  neck_delta_deg: number
  nose_rel_max: number
  nose_delta: number
  bad_hold_s: number
  too_close_cm: number
  sit_max_min: number
  buzzer_after_s: number
  slump_sos_s: number
  dark_brightness: number
  buzzer_enabled: boolean
  demo_mode: boolean
  sos_email: string | null
  sos_telegram_chat_id: string | null
  baseline_neck_deg: number | null
  baseline_nose_rel: number | null
  calibrated_at: string | null
  calibration_pending: boolean
  telegram_enabled: boolean
  email_enabled: boolean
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

/** History -> Phân tích (GET /posture/analytics), mirrors backend/app/schemas/analytics.py. */
export interface AlertTypeStat {
  type: AlertType
  count: number
  prev_count: number
  total_s: number
  avg_s: number | null
  max_s: number | null
  ack_rate: number | null
}

export interface AnalyticsData {
  days: number
  start: string
  alerts_by_type: AlertTypeStat[]
  /** Time from the red LED to sitting properly again (bad posture, too close). */
  fix_time: {
    avg_s: number | null
    median_s: number | null
    prev_avg_s: number | null
    samples: number
    by_day: { date: string; avg_s: number | null }[]
  }
  heatmap: { weekday: number; hour: number; bad_ratio: number; minutes: number }[]
  sessions: {
    count: number
    per_day: number | null
    avg_min: number | null
    longest_min: number | null
    over_limit: number
    limit_min: number
    breaks_per_day: number | null
  }
  fatigue: { label: string; bad_ratio: number | null; minutes: number }[]
  insights: { tone: 'good' | 'bad' | 'neutral'; text: string }[]
}
