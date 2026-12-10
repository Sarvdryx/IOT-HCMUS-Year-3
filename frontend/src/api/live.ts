import { http } from './http'

/** Shape of GET /live/state (backend/app/schemas/live.py). */
export interface EdgePoint {
  x: number
  y: number
  v: number
}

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
  /** Frames the AI analysed per second (capped, see live_posture.py --ai-fps). */
  fps: number
  /** Frames per second arriving from the camera = frame rate of the relay video (0 = unknown). */
  camera_fps?: number
  source: string
  /** The worker re-serves the camera at http://<backend host>:relay_port/stream (null = no relay). */
  relay_port: number | null
  truth_label: string
  /** Camera lost the frame because the user is too close to it (HC-SR04); status is then 'bad'. */
  close_up?: boolean
}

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
