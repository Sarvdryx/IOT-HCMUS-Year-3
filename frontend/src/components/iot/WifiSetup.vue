<!-- Form gửi Wi-Fi mới cho ESP32-CAM và theo dõi nhật ký kết nối. -->
<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import axios from 'axios'
import { wifiApi, type WifiLog } from '@/api/wifi'
import { getErrorMessage } from '@/api/http'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'

const ip = ref('192.168.4.1')
const ssid = ref('')
const password = ref('')
const adminPassword = ref('')
const busy = ref(false)
const error = ref('')
const result = ref('')
const resultKind = ref<'success' | 'info'>('info')
const logs = ref<WifiLog[]>([])
const logError = ref('')
const listening = ref(false)
const port = ref(4210)
const paused = ref(false)
let cursor = 0
let timer: ReturnType<typeof setTimeout> | undefined
let disposed = false

// Thông báo lỗi dễ hiểu.
function describeError(err: unknown): string {
  if (axios.isAxiosError(err) && typeof err.response?.data?.detail === 'string') return err.response.data.detail
  return getErrorMessage(err)
}

// Đọc nhật ký UDP định kỳ.
async function poll(): Promise<void> {
  try {
    if (!paused.value) {
      const response = await wifiApi.logs(cursor)
      if (disposed) return
      if (response.cursor < cursor) logs.value = []
      cursor = response.cursor
      logs.value = [...logs.value, ...response.entries].slice(-500)
      listening.value = response.listening
      port.value = response.port
      logError.value = response.error ?? ''
    }
  } catch (err) {
    if (!disposed) logError.value = describeError(err)
  } finally {
    if (!disposed) timer = setTimeout(poll, 2000)
  }
}

// Kiểm tra và gửi Wi-Fi mới.
async function submit(): Promise<void> {
  if (busy.value) return
  error.value = ''
  result.value = ''
  // Số byte UTF-8 của chuỗi.
  const bytes = (value: string) => new TextEncoder().encode(value).length
  if (!ssid.value.trim() || bytes(ssid.value) > 32) {
    error.value = 'Tên Wi-Fi cần từ 1 đến 32 byte UTF-8.'
    return
  }
  const size = bytes(password.value)
  if (size && !(size >= 8 && size <= 63) && !/^[0-9a-fA-F]{64}$/.test(password.value)) {
    error.value = 'Mật khẩu Wi-Fi cần 8–63 byte hoặc 64 ký tự hex. Để trống cho mạng mở.'
    return
  }
  busy.value = true
  try {
    const response = await wifiApi.change({ ip: ip.value.trim(), ssid: ssid.value, password: password.value, admin_password: adminPassword.value })
    result.value = response.message
    resultKind.value = response.status === 'accepted' ? 'success' : 'info'
  } catch (err) {
    error.value = describeError(err)
  } finally {
    password.value = ''
    adminPassword.value = ''
    busy.value = false
  }
}

onMounted(poll)
onUnmounted(() => {
  disposed = true
  clearTimeout(timer)
  password.value = ''
  adminPassword.value = ''
})
</script>

<template>
  <section class="bento grid-cols-1 xl:grid-cols-2">
    <BentoCell eyebrow="ESP32-CAM · Kết nối thật" title="Đổi mạng Wi-Fi">
      <p class="mb-6 text-sm leading-relaxed text-muted">
        Nhập IP hiện tại của ESP32-CAM, tên Wi-Fi 2.4 GHz mới và mật khẩu API của thiết bị.
        Máy chạy backend phải truy cập được IP này. IP mặc định khi ở chế độ thiết lập là 192.168.4.1.
      </p>
      <form class="space-y-5" @submit.prevent="submit">
        <FormField v-model="ip" label="IP ESP32-CAM hiện tại" placeholder="192.168.4.1" required :disabled="busy" />
        <FormField v-model="ssid" label="Tên Wi-Fi mới (SSID)" required :disabled="busy" hint="Tối đa 32 byte UTF-8. Giữ nguyên khoảng trắng nếu tên mạng có khoảng trắng." />
        <FormField v-model="password" label="Mật khẩu Wi-Fi mới" type="password" autocomplete="new-password" :disabled="busy" hint="Để trống nếu mạng không có mật khẩu." />
        <FormField v-model="adminPassword" label="Mật khẩu API ESP32-CAM" type="password" required :disabled="busy" hint="Tài khoản API: admin. Đây là mật khẩu thiết bị." />
        <FormAlert v-if="error">{{ error }}</FormAlert>
        <FormAlert v-if="result" :kind="resultKind">{{ result }}</FormAlert>
        <p class="text-[13px] leading-relaxed text-muted">Sau khi gửi, ESP32 có thể mất kết nối và nhận IP mới. HTTP thành công chỉ xác nhận đã nhận yêu cầu; xem log hoặc kiểm tra thiết bị trên mạng mới để xác nhận kết nối.</p>
        <button class="btn-primary" type="submit" :disabled="busy">{{ busy ? 'Đang gửi cấu hình…' : 'Gửi cấu hình Wi-Fi' }}</button>
      </form>
    </BentoCell>
    <BentoCell eyebrow="UDP · Nhật ký thật" title="Theo dõi kết nối Wi-Fi">
      <template #actions>
        <button type="button" class="btn-secondary" @click="paused = !paused">{{ paused ? 'Tiếp tục' : 'Tạm dừng' }}</button>
      </template>
      <p class="mb-4 text-sm text-muted">{{ paused ? 'Đã tạm dừng cập nhật' : listening ? `Đang lắng nghe UDP cổng ${port}` : 'Chưa nhận được trạng thái bộ lắng nghe' }}</p>
      <FormAlert v-if="logError" class="mb-4">{{ logError }}</FormAlert>
      <div class="h-80 overflow-auto rounded-lg border border-line bg-subtle p-4 font-mono text-xs leading-relaxed" role="log" aria-label="Nhật ký UDP ESP32-CAM">
        <p v-if="!logs.length" class="text-muted">Chưa có log. Firmware cần gửi UDP về IP LAN của máy chạy backend.</p>
        <p v-for="entry in logs" :key="entry.id" class="mb-2 whitespace-pre-wrap break-words text-ink">[{{ new Date(entry.timestamp).toLocaleTimeString('vi-VN') }}][{{ entry.source_ip }}] {{ entry.message }}</p>
      </div>
      <p class="mt-4 text-[13px] leading-relaxed text-muted">Hiển thị tối đa 500 log từ các thiết bị gửi đến backend, cập nhật mỗi 2 giây. UDP có thể mất gói; không có log chưa đủ để kết luận đổi Wi-Fi thất bại. Cấu hình địa chỉ nhận log trong firmware và cho phép UDP qua tường lửa.</p>
    </BentoCell>
  </section>
</template>
