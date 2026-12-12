// Danh sách ngưỡng cảnh báo và topic MQTT hiển thị trong trang Cài đặt.
import type { MonitorSettingsInput } from '@/api/iot'

export type NumKey = {
  [K in keyof MonitorSettingsInput]: MonitorSettingsInput[K] extends number ? K : never
}[keyof MonitorSettingsInput]

export interface ThresholdField {
  key: NumKey
  label: string
  unit: string
  min: number
  max: number
  step: number
  help: string
}

export interface ThresholdGroup {
  title: string
  fields: ThresholdField[]
}

export const THRESHOLD_GROUPS: ThresholdGroup[] = [
  {
    title: 'Ngồi sai',
    fields: [
      { key: 'nose_delta', label: 'Mũi tụt so với lúc ngồi thẳng', unit: 'vai', min: 0.05, max: 0.5, step: 0.005, help: 'Tính theo bề rộng vai, so với mốc hiệu chỉnh' },
      { key: 'nose_rel_max', label: 'Mũi so với vai khi chưa hiệu chỉnh', unit: 'vai', min: -0.6, max: 0, step: 0.01, help: 'Chỉ dùng khi chưa hiệu chỉnh' },
      { key: 'neck_delta_deg', label: 'Góc cổ vượt góc chuẩn', unit: '°', min: 5, max: 40, step: 0.5, help: 'Chỉ xét khi camera thấy tai' },
      { key: 'neck_max_deg', label: 'Góc cổ tối đa khi chưa hiệu chỉnh', unit: '°', min: 10, max: 90, step: 1, help: 'Mặc định 30°' },
      { key: 'bad_hold_s', label: 'Thời gian chờ trước khi báo', unit: 'giây', min: 3, max: 60, step: 1, help: 'Chống báo động giả, mặc định 10 giây' },
    ],
  },
  {
    title: 'Khoảng cách và ánh sáng',
    fields: [
      { key: 'too_close_cm', label: 'Khoảng cách tối thiểu', unit: 'cm', min: 20, max: 150, step: 1, help: 'Ngồi gần hơn quá thời gian chờ thì LED đỏ' },
      { key: 'dark_brightness', label: 'Độ sáng tối thiểu', unit: '/255', min: 0, max: 255, step: 1, help: 'Tối hơn 10 giây thì LED vàng, mặc định 40' },
    ],
  },
  {
    title: 'Ngồi lâu, còi và khẩn cấp',
    fields: [
      { key: 'sit_max_min', label: 'Ngồi liên tục tối đa', unit: 'phút', min: 1, max: 240, step: 1, help: 'Quá mức này LED đỏ nhắc đứng dậy, mặc định 45 phút' },
      { key: 'buzzer_after_s', label: 'LED đỏ bao lâu thì bật còi', unit: 'giây', min: 3, max: 120, step: 1, help: 'Mặc định 15 giây' },
      { key: 'slump_sos_s', label: 'Gục bao lâu thì báo khẩn cấp', unit: 'giây', min: 10, max: 300, step: 5, help: 'Còi kêu liên tục và gửi báo khẩn cấp, mặc định 30 giây' },
    ],
  },
]

export const MQTT_TOPICS = [
  { sub: 'state', help: 'Trạng thái hiện tại dạng JSON, broker giữ tin cuối' },
  { sub: 'status', help: 'Chỉ một từ: good, bad, slumped, no_person' },
  { sub: 'alert', help: 'Cảnh báo bắt đầu và kết thúc' },
  { sub: 'sos', help: 'Cảnh báo khẩn cấp' },
]
