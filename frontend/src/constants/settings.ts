// Nhãn ngưỡng cảnh báo và topic MQTT trong trang Cài đặt, số mặc định và giới hạn lấy từ backend.
import type { MonitorSettingsInput } from '@/api/iot'

export type NumKey = {
  [K in keyof MonitorSettingsInput]: MonitorSettingsInput[K] extends number ? K : never
}[keyof MonitorSettingsInput]

export interface ThresholdField {
  key: NumKey
  label: string
  unit: string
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
      { key: 'nose_delta', label: 'Mũi tụt so với lúc ngồi thẳng', unit: 'vai', help: 'Tính theo bề rộng vai, so với mốc hiệu chỉnh' },
      { key: 'nose_rel_max', label: 'Mũi so với vai khi chưa hiệu chỉnh', unit: 'vai', help: 'Chỉ dùng khi chưa hiệu chỉnh' },
      { key: 'neck_delta_deg', label: 'Góc cổ vượt góc chuẩn', unit: '°', help: 'Chỉ xét khi camera thấy tai' },
      { key: 'neck_max_deg', label: 'Góc cổ tối đa khi chưa hiệu chỉnh', unit: '°', help: '' },
      { key: 'bad_hold_s', label: 'Thời gian chờ trước khi LED đỏ', unit: 'giây', help: 'Áp dụng cho ngồi sai và ngồi quá gần' },
    ],
  },
  {
    title: 'Khoảng cách và ánh sáng',
    fields: [
      { key: 'too_close_cm', label: 'Khoảng cách tối thiểu', unit: 'cm', help: 'Ngồi gần hơn quá thời gian chờ thì LED đỏ' },
      { key: 'dark_brightness', label: 'Độ sáng tối thiểu', unit: '/255', help: 'Tối hơn mức này một lúc thì LED vàng' },
    ],
  },
  {
    title: 'Còi và khẩn cấp',
    fields: [
      { key: 'buzzer_after_s', label: 'LED đỏ bao lâu thì bật còi', unit: 'giây', help: '' },
      { key: 'slump_sos_s', label: 'Gục bao lâu thì báo khẩn cấp', unit: 'giây', help: 'Còi kêu liên tục và gửi báo khẩn cấp' },
    ],
  },
]

export const MQTT_TOPICS = [
  { sub: 'state', help: 'Trạng thái hiện tại dạng JSON, broker giữ tin cuối' },
  { sub: 'status', help: 'Chỉ một từ: good, bad, slumped, no_person' },
  { sub: 'alert', help: 'Cảnh báo bắt đầu và kết thúc' },
  { sub: 'sos', help: 'Cảnh báo khẩn cấp' },
]
