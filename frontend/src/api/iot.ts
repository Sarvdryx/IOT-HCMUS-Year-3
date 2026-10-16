/**
 * IoT data access. Today every call resolves mock data after a short delay so loading
 * states are exercised. When the backend endpoints exist, replace each body with an
 * `http.get(...)` call — pages and types stay unchanged.
 */
import {
  DEFAULT_THRESHOLDS,
  mockAdminDevices,
  mockAiLogs,
  mockAlerts,
  mockDashboard,
  mockDevice,
  mockHistory,
  mockOverview,
} from '@/mocks/iot'
import type {
  AiInferenceLog,
  AlertThresholds,
  DailySummary,
  DashboardData,
  Device,
  PostureAlert,
  SystemOverview,
} from '@/types/iot'

const delay = <T>(value: T, ms = 350): Promise<T> => new Promise((resolve) => setTimeout(() => resolve(value), ms))

let thresholds: AlertThresholds = structuredClone(DEFAULT_THRESHOLDS)

export type HistoryRange = 'week' | 'month' | 'quarter'
const RANGE_DAYS: Record<HistoryRange, number> = { week: 7, month: 30, quarter: 90 }

export const iotApi = {
  dashboard: (): Promise<DashboardData> => delay(mockDashboard()), // GET /posture/dashboard
  history: (range: HistoryRange): Promise<DailySummary[]> => delay(mockHistory(RANGE_DAYS[range])), // GET /posture/history?range=
  alerts: (): Promise<PostureAlert[]> => delay(mockAlerts(30)), // GET /alerts
  myDevices: (): Promise<Device[]> => delay([mockDevice()]), // GET /devices
  // ---- admin ----
  overview: (): Promise<SystemOverview> => delay(mockOverview()), // GET /admin/overview
  allDevices: (): Promise<Device[]> => delay(mockAdminDevices()), // GET /admin/devices
  aiLogs: (): Promise<AiInferenceLog[]> => delay(mockAiLogs()), // GET /admin/ai-logs
  getThresholds: (): Promise<AlertThresholds> => delay(structuredClone(thresholds)), // GET /admin/thresholds
  saveThresholds: (t: AlertThresholds): Promise<AlertThresholds> => {
    thresholds = structuredClone(t)
    return delay(structuredClone(thresholds), 500) // PUT /admin/thresholds
  },
  resetThresholds: (): Promise<AlertThresholds> => {
    thresholds = structuredClone(DEFAULT_THRESHOLDS)
    return delay(structuredClone(thresholds))
  },
}
