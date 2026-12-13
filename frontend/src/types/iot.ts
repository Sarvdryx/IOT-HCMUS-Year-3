// Kiểu dữ liệu giám sát tư thế dùng chung cho các trang.

// Trạng thái tư thế hiển thị.
export type PostureStatus = 'good' | 'bad' | 'away'
// Trạng thái ánh sáng.
export type EnvironmentStatus = 'ok' | 'poor'
// Màu LED.
export type LedColor = 'green' | 'red' | 'yellow' | 'off'
// Trạng thái kết nối thiết bị.
export type ConnectionStatus = 'online' | 'offline'

// Một số liệu tư thế của thiết bị.
export interface PostureReading {
  ts: string
  status: PostureStatus
  neck_angle_deg: number
  shoulder_tilt_deg: number
  back_angle_deg: number
  distance_cm: number | null
  confidence: number
  environment: EnvironmentStatus
  brightness: number
  led: LedColor
  keypoints: Keypoints | null
  ai: AiExtras
}

// Trạng thái gốc từ AI.
export type AiStatus = 'good' | 'bad' | 'slumped' | 'no_person' | 'unknown'

// Thông tin thêm từ edge worker.
export interface AiExtras {
  status: AiStatus
  nose_rel: number | null
  nose_limit: number | null
  neck_limit_deg: number | null
  ear_in_frame: boolean
  close_up: boolean
  calibrated: boolean
  buzzer: 'off' | 'beep' | 'continuous'
  active_alerts: string[]
  fps: number
  camera_fps: number
  inference_ms: number
  truth_label: string
  age_s: number
}

// Một điểm trên khung vẽ.
export interface Point {
  x: number
  y: number
}

// Các điểm khung xương để vẽ.
export interface Keypoints {
  head: Point
  neck: Point
  l_shoulder: Point
  r_shoulder: Point
  mid_hip: Point
  l_hip: Point
  r_hip: Point
}

// Thông tin thiết bị.
export interface Device {
  id: string
  name: string
  owner_username: string
  status: ConnectionStatus
  firmware: string
  ip: string | null
  rssi_dbm: number | null
  last_seen: string
  camera: { resolution: string; fps: number }
  servo: { pan_deg: number; tilt_deg: number }
  led: LedColor
  buzzer_enabled: boolean
  sensors: { ultrasonic: boolean; camera: boolean; led: boolean; buzzer: boolean }
  claimable?: boolean
  owned_by_me?: boolean
}

// Loại cảnh báo.
export type AlertType =
  | 'bad_posture'
  | 'too_close'
  | 'poor_environment'
  | 'slumped'
  | 'drowsy'
  | 'device_offline'

// Một cảnh báo.
export interface PostureAlert {
  id: string
  ts: string
  type: AlertType
  message: string
  duration_seconds: number
  device_id: string
  acknowledged: boolean
  sos_sent?: boolean
}

// Cài đặt ngưỡng của người dùng.
export interface MonitorSettings {
  neck_max_deg: number
  neck_delta_deg: number
  nose_rel_max: number
  nose_delta: number
  bad_hold_s: number
  too_close_cm: number
  buzzer_after_s: number
  slump_sos_s: number
  dark_brightness: number
  buzzer_enabled: boolean
  demo_mode: boolean
  sos_email: string | null
  sos_telegram_chat_id: string | null
  sos_ntfy_topic: string | null
  baseline_neck_deg: number | null
  baseline_nose_rel: number | null
  calibrated_at: string | null
  calibration_pending: boolean
  telegram_enabled: boolean
  email_enabled: boolean
  ntfy_server: string
  mqtt_enabled: boolean
  mqtt_connected: boolean
  mqtt_broker: string
  mqtt_topic: string
  limits: Record<string, SettingLimit>
  display: { shoulder_tilt_warn_deg: number; demo_speed: number }
  pomodoro: PomodoroRules
}

// Quy tắc Pomodoro lấy từ config/monitoring.toml qua backend.
export interface PomodoroRules {
  focus_default: number
  focus_min: number
  focus_max: number
  focus_step: number
  break_default: number
  break_min: number
  break_max: number
  break_step: number
  presets: [number, number][]
  complete_ratio: number
}

// Mặc định và giới hạn của một ngưỡng, lấy từ config/monitoring.toml qua backend.
export interface SettingLimit {
  default: number
  min: number
  max: number
  step: number
}

// Tổng hợp một ngày.
export interface DailySummary {
  date: string
  score: number
  good_minutes: number
  bad_minutes: number
  away_minutes: number
  alerts: number
  avg_neck_angle_deg: number
}

// Số liệu một giờ trong ngày.
export interface HourStat {
  hour: number
  good_minutes: number
  bad_minutes: number
  neck_deg: number | null
  alerts: number
}

// Một phiên tập trung Pomodoro kèm điểm tư thế trong phiên.
export interface FocusSession {
  started_at: string
  ended_at: string
  planned_min: number
  actual_min: number
  completed: boolean
  score: number | null
  good_minutes: number
  bad_minutes: number
}

// Tổng hợp phiên tập trung trong một ngày.
export interface DayFocus {
  count: number
  completed: number
  focus_min: number
  score: number | null
  sessions: FocusSession[]
}

// Chi tiết một ngày trên trang Lịch sử.
export interface DayDetail {
  date: string
  hourly: HourStat[]
  focus: DayFocus
  alerts: PostureAlert[]
}

// Một đoạn trạng thái liên tục.
export interface StatusSegment {
  start: string
  end: string
  status: PostureStatus
}

// Dữ liệu trang Dashboard.
export interface DashboardData {
  today: DailySummary
  week: DailySummary[]
  timeline: StatusSegment[]
  hourly_neck_angle: { hour: number; value: number | null }[]
  device: Device | null
  recent_alerts: PostureAlert[]
}


// Thống kê một loại cảnh báo.
export interface AlertTypeStat {
  type: AlertType
  count: number
  prev_count: number
  total_s: number
  avg_s: number | null
  max_s: number | null
  ack_rate: number | null
}

// Dữ liệu trang Phân tích.
export interface AnalyticsData {
  days: number
  start: string
  alerts_by_type: AlertTypeStat[]
  fix_time: {
    avg_s: number | null
    median_s: number | null
    prev_avg_s: number | null
    samples: number
    by_day: { date: string; avg_s: number | null }[]
  }
  heatmap: { weekday: number; hour: number; bad_ratio: number; minutes: number }[]
  focus: {
    count: number
    completed: number
    per_day: number | null
    avg_min: number | null
    focus_score: number | null
    other_score: number | null
  }
  fatigue: { label: string; bad_ratio: number | null; minutes: number }[]
  insights: { tone: 'good' | 'bad' | 'neutral'; text: string }[]
}

// Số cảnh báo của một ngày, dùng cho lịch cảnh báo.
export interface AlertDay {
  date: string
  count: number
  unread: number
}

// Một bản ghi tư thế 5 giây đúng như lưu trong DB.
export interface ReadingRow {
  ts: string
  device: string
  status: AiStatus
  neck_angle_deg: number | null
  nose_rel: number | null
  shoulder_tilt_deg: number | null
  distance_cm: number | null
  brightness: number | null
  confidence: number | null
  led: LedColor
}

// Một trang bản ghi tư thế kèm tổng số và số đếm theo trạng thái.
export interface ReadingPage {
  total: number
  by_status: Partial<Record<AiStatus, number>>
  items: ReadingRow[]
}

// Một cảnh báo đúng như lưu trong DB.
export interface AlertRow {
  started_at: string
  ended_at: string | null
  duration_s: number | null
  type: string
  device: string
  acknowledged: boolean
  sos_sent: boolean
}
