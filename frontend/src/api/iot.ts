// Gọi API giám sát: thiết bị, servo, dashboard, lịch sử, phân tích, cảnh báo, cài đặt.
import { http } from './http'
import type { AlertDay, AnalyticsData, DailySummary, DashboardData, DayDetail, Device, MonitorSettings, PostureAlert } from '@/types/iot'

// Số ngày của trang Lịch sử.
export type HistoryRange = 'week' | 'month' | 'quarter'
// Hướng xoay servo.
export type ServoDirection = 'up' | 'down' | 'left' | 'right'
// Dữ liệu gửi khi lưu cài đặt.
export type MonitorSettingsInput = Omit<
  MonitorSettings,
  | 'baseline_neck_deg' | 'baseline_nose_rel' | 'calibrated_at' | 'calibration_pending' | 'telegram_enabled' | 'email_enabled'
  | 'ntfy_server' | 'mqtt_enabled' | 'mqtt_connected' | 'mqtt_broker' | 'mqtt_topic'
>

export const iotApi = {
  dashboard: async (): Promise<DashboardData> => (await http.get<DashboardData>('/posture/dashboard')).data,
  // compare=true trả gấp đôi số ngày: nửa đầu là kỳ trước liền kề.
  history: async (range: HistoryRange, compare = false): Promise<DailySummary[]> =>
    (await http.get<DailySummary[]>('/posture/history', { params: { range, compare } })).data,
  day: async (date: string): Promise<DayDetail> => (await http.get<DayDetail>('/posture/day', { params: { date } })).data,
  analytics: async (range: HistoryRange): Promise<AnalyticsData> =>
    (await http.get<AnalyticsData>('/posture/analytics', { params: { range } })).data,

  alerts: async (date?: string): Promise<PostureAlert[]> =>
    (await http.get<PostureAlert[]>('/alerts', { params: date ? { date } : undefined })).data,
  alertDays: async (from: string, to: string): Promise<AlertDay[]> =>
    (await http.get<AlertDay[]>('/alerts/days', { params: { from, to } })).data,
  ackAlert: async (id: string): Promise<void> => {
    await http.post(`/alerts/${id}/ack`)
  },
  ackAllAlerts: async (): Promise<void> => {
    await http.post('/alerts/ack-all')
  },

  myDevices: async (): Promise<Device[]> => (await http.get<Device[]>('/devices')).data,
  claimDevice: async (id: string): Promise<Device> => (await http.post<Device>(`/devices/${id}/claim`)).data,
  releaseDevice: async (id: string): Promise<void> => {
    await http.post(`/devices/${id}/release`)
  },
  renameDevice: async (id: string, name: string): Promise<void> => {
    await http.patch(`/devices/${id}`, { name })
  },
  servoAngles: async (id: string, signal: AbortSignal): Promise<Device['servo']> =>
    (await http.get<Device['servo']>(`/devices/${id}/servo`, { signal })).data,
  moveServo: async (id: string, direction: ServoDirection, signal: AbortSignal): Promise<Device['servo']> =>
    (await http.post<Device['servo']>(`/devices/${id}/servo`, { direction }, { signal })).data,
  setServo: async (id: string, angles: Partial<Device['servo']>, signal: AbortSignal): Promise<Device['servo']> =>
    (await http.post<Device['servo']>(`/devices/${id}/servo`, angles, { signal })).data,

  settings: async (): Promise<MonitorSettings> => (await http.get<MonitorSettings>('/settings/monitoring')).data,
  saveSettings: async (s: MonitorSettingsInput): Promise<MonitorSettings> =>
    (await http.put<MonitorSettings>('/settings/monitoring', s)).data,
  resetSettings: async (): Promise<MonitorSettings> => (await http.post<MonitorSettings>('/settings/monitoring/reset')).data,
  setDemo: async (demo_mode: boolean): Promise<MonitorSettings> =>
    (await http.put<MonitorSettings>('/settings/monitoring/demo', { demo_mode })).data,
  calibrate: async (): Promise<string> => (await http.post<{ message: string }>('/settings/monitoring/calibrate')).data.message,
  buzzerTest: async (): Promise<string> =>
    (await http.post<{ message: string }>('/settings/monitoring/buzzer-test')).data.message,
  sosTest: async (): Promise<string> => (await http.post<{ message: string }>('/settings/monitoring/sos-test')).data.message,
}
