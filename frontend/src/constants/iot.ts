import type { AlertThresholds, AlertType } from '@/types/iot'

/** Fallback thresholds while the user's monitoring settings are still loading. */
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
