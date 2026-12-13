// Nhãn tiếng Việt của các loại cảnh báo.
import type { AlertType } from '@/types/iot'

export const ALERT_LABEL: Record<AlertType, string> = {
  bad_posture: 'Ngồi sai tư thế',
  too_close: 'Ngồi quá gần',
  poor_environment: 'Môi trường kém',
  slumped: 'Nghi gục xuống bàn',
  drowsy: 'Có dấu hiệu buồn ngủ',
  device_offline: 'Thiết bị mất kết nối',
}
