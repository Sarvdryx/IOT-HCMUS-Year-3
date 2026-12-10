// Gọi API trạng thái trực tiếp do edge worker đẩy lên.
import { http } from './http'

// Một điểm khung xương.
export interface EdgePoint {
  x: number
  y: number
  v: number
}

// Kết quả AI của khung hình mới nhất.
export interface EdgeState {
  status: 'good' | 'bad' | 'slumped' | 'no_person' | 'unknown'
  neck_angle_deg: number | null
  ear_in_frame: boolean
  shoulder_tilt_deg: number | null
  nose_rel: number | null
  shoulder_width: number | null
  brightness: number
  confidence: number
  distance_cm: number | null
  led: 'green' | 'yellow' | 'red' | 'off'
  buzzer: 'off' | 'beep' | 'continuous'
  active_alerts: string[]
  sitting_s: number
  calibrated: boolean
  neck_limit_deg: number | null
  nose_limit: number | null
  keypoints: Record<string, EdgePoint>
  inference_ms: number
  fps: number
  camera_fps?: number
  source: string
  relay_port: number | null
  truth_label: string
  close_up?: boolean
}

// Phản hồi GET /live/state.
export interface LiveState {
  device_id: string | null
  device_name: string | null
  owned_by_me: boolean
  state: EdgeState | null
  received_at: string | null
  age_s: number | null
}

export const liveApi = {
  state: async (signal?: AbortSignal): Promise<LiveState> =>
    (await http.get<LiveState>('/live/state', { signal, timeout: 3000 })).data,
}
