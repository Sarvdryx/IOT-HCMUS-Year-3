// Cài đặt ngưỡng cảnh báo của người dùng: tải, sửa, lưu, khôi phục, hiệu chỉnh tư thế, gửi thử SOS.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi, type MonitorSettingsInput } from '@/api/iot'
import { useToastStore } from '@/stores/toast'
import type { MonitorSettings } from '@/types/iot'

const CALIBRATE_TIMEOUT_MS = 20_000

// Lấy phần người dùng sửa được từ cài đặt đầy đủ.
function toInput(s: MonitorSettings): MonitorSettingsInput {
  return {
    neck_max_deg: s.neck_max_deg,
    neck_delta_deg: s.neck_delta_deg,
    nose_rel_max: s.nose_rel_max,
    nose_delta: s.nose_delta,
    bad_hold_s: s.bad_hold_s,
    too_close_cm: s.too_close_cm,
    buzzer_after_s: s.buzzer_after_s,
    slump_sos_s: s.slump_sos_s,
    dark_brightness: s.dark_brightness,
    buzzer_enabled: s.buzzer_enabled,
    demo_mode: s.demo_mode,
    sos_email: s.sos_email,
    sos_telegram_chat_id: s.sos_telegram_chat_id,
    sos_ntfy_topic: s.sos_ntfy_topic,
  }
}

export const useMonitorSettingsStore = defineStore('monitorSettings', () => {
  const toast = useToastStore()
  const full = ref<MonitorSettings | null>(null)
  const form = ref<MonitorSettingsInput | null>(null)
  const saved = ref('')
  const saving = ref(false)
  const calibrating = ref(false)
  const error = ref('')
  let pollTimer: number | undefined

  const dirty = computed(() => !!form.value && JSON.stringify(form.value) !== saved.value)

  // Nhận bản cài đặt mới từ server và đặt lại form theo nó.
  function apply(s: MonitorSettings): void {
    full.value = s
    form.value = toInput(s)
    saved.value = JSON.stringify(form.value)
  }

  // Tải cài đặt từ server.
  async function load(): Promise<void> {
    error.value = ''
    try {
      apply(await iotApi.settings())
    } catch (err) {
      error.value = getErrorMessage(err)
    }
  }

  // Lưu các thay đổi trên form.
  async function save(): Promise<void> {
    if (!form.value) return
    saving.value = true
    error.value = ''
    try {
      apply(await iotApi.saveSettings({
        ...form.value,
        sos_email: form.value.sos_email?.trim() || null,
        sos_telegram_chat_id: null,
        sos_ntfy_topic: form.value.sos_ntfy_topic?.trim() || null,
      }))
      toast.success('Đã lưu. Thiết bị áp dụng trong khoảng 1 giây')
    } catch (err) {
      error.value = getErrorMessage(err)
    } finally {
      saving.value = false
    }
  }

  // Bỏ các thay đổi chưa lưu.
  function discard(): void {
    if (saved.value) form.value = JSON.parse(saved.value) as MonitorSettingsInput
  }

  // Đưa ngưỡng về giá trị mặc định, giữ hiệu chỉnh và người nhận khẩn cấp.
  async function reset(): Promise<void> {
    try {
      apply(await iotApi.resetSettings())
      toast.info('Đã khôi phục ngưỡng mặc định')
    } catch (err) {
      toast.error(getErrorMessage(err))
    }
  }

  // Bật hoặc tắt chế độ demo ngay, giữ nguyên các thay đổi khác chưa lưu trên form.
  async function toggleDemo(): Promise<MonitorSettings> {
    const current = full.value ?? (await iotApi.settings())
    const next = await iotApi.setDemo(!current.demo_mode)
    full.value = next
    if (form.value) {
      form.value.demo_mode = next.demo_mode
      const base = JSON.parse(saved.value || '{}') as MonitorSettingsInput
      saved.value = JSON.stringify({ ...base, demo_mode: next.demo_mode })
    }
    return next
  }

  // Yêu cầu thiết bị hiệu chỉnh tư thế chuẩn và chờ kết quả.
  async function calibrate(): Promise<void> {
    error.value = ''
    try {
      toast.info(await iotApi.calibrate())
    } catch (err) {
      error.value = getErrorMessage(err)
      return
    }
    calibrating.value = true
    const before = full.value?.calibrated_at ?? null
    const started = Date.now()
    // Hỏi server mỗi giây cho tới khi có mốc hiệu chỉnh mới hoặc hết thời gian.
    const poll = async (): Promise<void> => {
      const s = await iotApi.settings().catch(() => null)
      const done = !!s && s.calibrated_at !== before
      if (s && (done || (!s.calibration_pending && Date.now() - started > 3000))) {
        calibrating.value = false
        full.value = s
        if (done) toast.success('Đã hiệu chỉnh tư thế chuẩn')
        else toast.error('Hiệu chỉnh thất bại: camera chưa thấy rõ mũi và hai vai')
        return
      }
      if (Date.now() - started < CALIBRATE_TIMEOUT_MS) pollTimer = window.setTimeout(poll, 1000)
      else calibrating.value = false
    }
    pollTimer = window.setTimeout(poll, 1500)
  }

  // Dừng việc chờ kết quả hiệu chỉnh khi rời trang.
  function stopPolling(): void {
    window.clearTimeout(pollTimer)
    calibrating.value = false
  }

  // Gửi thử tin khẩn cấp, lưu trước nếu còn thay đổi.
  async function sosTest(): Promise<void> {
    if (dirty.value) await save()
    try {
      toast.success(await iotApi.sosTest())
    } catch (err) {
      toast.error(getErrorMessage(err))
    }
  }

  return { full, form, saving, calibrating, error, dirty, load, save, discard, reset, toggleDemo, calibrate, stopPolling, sosTest }
})
