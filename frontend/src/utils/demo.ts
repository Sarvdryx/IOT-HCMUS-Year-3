// Chế độ demo: tua nhanh đồng hồ Pomodoro theo hệ số trong config.
import type { MonitorSettings } from '@/types/iot'

const SAMPLE_MIN = 25

// Hệ số tua đang áp dụng, tắt demo thì bằng 1.
export function demoSpeed(s: MonitorSettings | null): number {
  return s?.demo_mode ? s.display.demo_speed : 1
}

// Câu mô tả chế độ demo, ví dụ phiên 25 phút còn khoảng 17 giây.
export function demoSummary(s: MonitorSettings): string {
  const speed = s.display.demo_speed
  const seconds = Math.round((SAMPLE_MIN * 60) / speed)
  return `Tua nhanh đồng hồ Pomodoro ${speed} lần, phiên ${SAMPLE_MIN} phút còn khoảng ${seconds} giây`
}
