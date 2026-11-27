import { http } from './http'

export interface DiscoveredCamera {
  id: string
  ip: string
  mode: 'STA' | 'AP'
  last_seen: string
}

export interface CameraDiscovery {
  listening: boolean
  port: number
  error: string | null
  cameras: DiscoveredCamera[]
}

export const cameraApi = {
  discover: async (signal: AbortSignal): Promise<CameraDiscovery> =>
    (await http.get<CameraDiscovery>('/admin/esp32/cameras', { signal })).data,
}
