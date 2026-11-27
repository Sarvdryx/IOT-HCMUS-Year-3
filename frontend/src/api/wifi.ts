import { http } from './http'

export interface WifiLog {
  id: number
  timestamp: string
  source_ip: string
  message: string
}

export interface WifiLogs {
  listening: boolean
  port: number
  error: string | null
  cursor: number
  entries: WifiLog[]
}

export const wifiApi = {
  change: async (payload: { ip: string; ssid: string; password: string; admin_password: string }) =>
    (await http.post<{ status: 'accepted' | 'unconfirmed'; message: string }>('/admin/esp32/wifi', payload)).data,
  logs: async (after: number) =>
    (await http.get<WifiLogs>('/admin/esp32/wifi/logs', { params: { after } })).data,
}
