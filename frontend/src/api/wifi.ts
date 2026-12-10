// Gọi API cấu hình Wi-Fi cho ESP32-CAM.
import { http } from './http'

// Một dòng nhật ký UDP.
export interface WifiLog {
  id: number
  timestamp: string
  source_ip: string
  message: string
}

// Danh sách nhật ký UDP.
export interface WifiLogs {
  listening: boolean
  port: number
  error: string | null
  cursor: number
  entries: WifiLog[]
}

export const wifiApi = {
  change: async (payload: { ip: string; ssid: string; password: string; admin_password: string }) =>
    (await http.post<{ status: 'accepted' | 'unconfirmed'; message: string }>('/esp32/wifi', payload)).data,
  logs: async (after: number) =>
    (await http.get<WifiLogs>('/esp32/wifi/logs', { params: { after } })).data,
}
