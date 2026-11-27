<script setup lang="ts">
import { computed, ref } from 'vue'
import LineChart from '@/components/charts/LineChart.vue'
import CameraFeed from '@/components/iot/CameraFeed.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import MetricBar from '@/components/iot/MetricBar.vue'
import PanTiltControl from '@/components/iot/PanTiltControl.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useCameraDiscovery } from '@/composables/useCameraDiscovery'
import { useLiveStream } from '@/composables/useLiveStream'
import { DEFAULT_THRESHOLDS as T, mockDevice } from '@/mocks/iot'
import { useToastStore } from '@/stores/toast'
import { useAuthStore } from '@/stores/auth'
import { fmtClock } from '@/utils/format'

const toast = useToastStore()
const device = mockDevice()
const { reading: r, history, paused, resetSession } = useLiveStream({ historySize: 60 })

const auth = useAuthStore()
const { cameras, error: discoveryError, listening, port: discoveryPort, checked } = useCameraDiscovery()
const connectionMode = ref<'auto' | 'manual'>(auth.isAdmin ? 'auto' : 'manual')
const autoConnect = ref(true)
const selectedCameraId = ref('')
const autoCamera = computed(() => {
  if (!auth.isAdmin || !listening.value || discoveryError.value) return null
  if (selectedCameraId.value) return cameras.value.find((camera) => camera.id === selectedCameraId.value) ?? null
  return cameras.value.length === 1 ? cameras.value[0] ?? null : null
})
const cameraIp = ref('')
const manualCameraIp = ref('')
const activeCameraIp = computed(() => connectionMode.value === 'manual' ? manualCameraIp.value : autoConnect.value ? autoCamera.value?.ip ?? '' : '')
const cameraError = ref('')
const cameraAttempt = ref(0)
const isHttps = window.location.protocol === 'https:'
const streamUrl = computed(() => activeCameraIp.value && !isHttps ? `http://${activeCameraIp.value}:81/stream` : null)
const discoveryStatus = computed(() => {
  if (!autoConnect.value) return 'Đã tắt tự kết nối camera.'
  if (!checked.value) return 'Đang tìm camera…'
  if (!listening.value) return 'Chưa nhận được thông báo camera.'
  if (selectedCameraId.value && !autoCamera.value) return 'Camera đã chọn không còn gửi thông báo. Đang chờ thiết bị kết nối lại…'
  if (autoCamera.value) return `Đã tìm thấy ESP32-CAM · ${autoCamera.value.ip} · ${autoCamera.value.mode}`
  if (cameras.value.length > 1) return 'Tìm thấy nhiều camera. Chọn thiết bị muốn xem bên dưới.'
  return 'Đang chờ ESP32-CAM. Thiết bị thường gửi thông báo mỗi 5 giây.'
})

function connectCamera(): void {
  cameraError.value = ''
  const ip = cameraIp.value.trim()
  const octets = ip.split('.')
  if (octets.length !== 4 || octets.some((part) => !/^(0|[1-9]\d{0,2})$/.test(part) || Number(part) > 255)) {
    cameraError.value = 'Nhập địa chỉ IPv4, ví dụ 192.168.1.88 (không kèm http:// hoặc cổng).'
    return
  }
  manualCameraIp.value = ip
  cameraIp.value = ip
  cameraAttempt.value += 1
  paused.value = false
}

function disconnectCamera(): void {
  if (connectionMode.value === 'auto') autoConnect.value = false
  else manualCameraIp.value = ''
  cameraError.value = ''
}

function reconnectCamera(): void {
  autoConnect.value = true
  cameraAttempt.value += 1
  paused.value = false
}

const pan = ref(device.servo.pan_deg)
const tilt = ref(device.servo.tilt_deg)
const buzzer = ref(device.buzzer_enabled)

const sittingPct = computed(() => (r.value ? Math.min(100, (r.value.sitting_seconds / (T.sitting_max_minutes * 60)) * 100) : 0))
const sittingOver = computed(() => (r.value?.sitting_seconds ?? 0) > T.sitting_max_minutes * 60)
const neckSeries = computed(() =>
  history.value.map((h, i) => ({ label: i === history.value.length - 1 ? 'bây giờ' : `-${history.value.length - 1 - i}s`, value: h.neck_angle_deg })),
)
const verdict = computed(() => {
  const v = r.value
  if (!v) return { title: 'Đang kết nối thiết bị…', text: '' }
  if (v.status === 'away') return { title: 'Không thấy người dùng', text: 'Hãy ngồi vào giữa khung hình camera.' }
  if (v.status === 'bad') {
    if (v.neck_angle_deg > T.neck_angle_max_deg) return { title: 'Bạn đang cúi đầu', text: 'Nâng màn hình ngang tầm mắt, kéo cằm về sau.' }
    return { title: 'Vai đang lệch', text: 'Thả lỏng vai, giữ hai vai ngang nhau.' }
  }
  if (sittingOver.value) return { title: 'Đến lúc đứng dậy', text: `Bạn đã ngồi hơn ${T.sitting_max_minutes} phút. Vận động 3–5 phút.` }
  if (v.environment === 'poor') return { title: 'Thiếu ánh sáng', text: 'Bật thêm đèn để camera nhận diện chính xác.' }
  return { title: 'Tư thế tốt', text: 'Giữ nguyên nhé.' }
})

function togglePause(): void {
  paused.value = !paused.value
}
function testBuzzer(): void {
  toast.info('Đã gửi lệnh “kêu thử” tới còi chíp (mô phỏng).')
}
function applyServo(): void {
  toast.success(`Đã gửi góc camera: pan ${pan.value}°, tilt ${tilt.value}° (mô phỏng).`)
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Thời gian thực" title="Giám sát trực tiếp" :description="streamUrl ? `Nguồn camera · ${activeCameraIp}` : 'Chưa mở luồng camera · Đang hiển thị dữ liệu mô phỏng'">
      <template #actions>
        <span class="text-xs text-muted">Số đo tư thế: mô phỏng</span>
        <button class="btn-secondary" @click="togglePause">
          <AppIcon :name="paused ? 'play' : 'pause'" :size="16" /> {{ paused ? 'Tiếp tục' : 'Tạm dừng' }}
        </button>
      </template>
    </PageHeader>

    <section class="bento grid-cols-1 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <!-- Camera -->
      <BentoCell eyebrow="ESP32-CAM" :title="streamUrl ? 'Camera trực tiếp' : 'Khung xương tư thế · Mô phỏng'">
        <template #actions>
          <span v-if="!streamUrl" class="num text-xs text-muted">Độ tin cậy mô phỏng {{ r ? Math.round(r.confidence * 100) : '—' }}%</span>
        </template>
        <div class="mb-6 space-y-4">
          <div v-if="auth.isAdmin" class="flex flex-wrap gap-4 text-sm" role="group" aria-label="Cách kết nối camera">
            <label class="flex items-center gap-2"><input v-model="connectionMode" type="radio" value="auto" name="camera-mode" /> Tự tìm camera</label>
            <label class="flex items-center gap-2"><input v-model="connectionMode" type="radio" value="manual" name="camera-mode" /> Nhập IP thủ công</label>
          </div>
          <div v-if="connectionMode === 'auto' && auth.isAdmin" class="space-y-4">
            <p class="text-sm text-muted" role="status">{{ discoveryStatus }}</p>
            <div v-if="cameras.length > 1 || selectedCameraId" class="space-y-2">
              <label for="discovered-camera" class="text-sm font-medium text-ink">Camera muốn xem</label>
              <select id="discovered-camera" v-model="selectedCameraId" class="input">
                <option value="">Tự chọn khi chỉ có một camera</option>
                <option v-if="selectedCameraId && !cameras.some(camera => camera.id === selectedCameraId)" :value="selectedCameraId">{{ selectedCameraId }} · Đang chờ kết nối lại</option>
                <option v-for="camera in cameras" :key="camera.id" :value="camera.id">{{ camera.id }} · {{ camera.ip }} · {{ camera.mode }}</option>
              </select>
            </div>
            <FormAlert v-if="discoveryError">{{ discoveryError }}</FormAlert>
            <p v-if="!cameras.length && checked" class="text-xs leading-relaxed text-muted">Máy backend cần cùng mạng với ESP32-CAM và nhận được thông báo UDP cổng {{ discoveryPort }}. Máy mở trình duyệt cũng cần truy cập được camera.</p>
            <div class="flex flex-wrap gap-3">
              <button type="button" class="btn-primary" @click="reconnectCamera">{{ autoConnect ? 'Kết nối lại camera' : 'Bật tự kết nối' }}</button>
              <button v-if="autoConnect" type="button" class="btn-secondary" @click="disconnectCamera">Tắt tự kết nối</button>
            </div>
          </div>
          <p v-if="!auth.isAdmin" class="text-xs text-muted">Tự tìm camera hiện dành cho tài khoản admin. Bạn có thể kết nối bằng IP thủ công.</p>
          <form v-if="connectionMode === 'manual'" class="space-y-4" @submit.prevent="connectCamera">
            <FormField v-model="cameraIp" label="IP ESP32-CAM" placeholder="192.168.1.88" required hint="Máy đang mở trình duyệt cần cùng mạng với ESP32-CAM hoặc có đường mạng tới thiết bị." />
            <div class="flex flex-wrap gap-3">
              <button type="submit" class="btn-primary">{{ streamUrl ? 'Kết nối lại / Đổi IP' : 'Kết nối camera' }}</button>
              <button v-if="streamUrl" type="button" class="btn-secondary" @click="disconnectCamera">Ngắt camera</button>
            </div>
            <FormAlert v-if="cameraError">{{ cameraError }}</FormAlert>
          </form>
          <FormAlert v-if="activeCameraIp && isHttps">Đã tìm thấy địa chỉ camera nhưng trang HTTPS không thể nhúng trực tiếp camera HTTP theo IP. Hãy dùng giao diện HTTP trong mạng nội bộ hoặc cấu hình proxy HTTPS cho camera.</FormAlert>
          <a v-if="streamUrl" :href="streamUrl" target="_blank" rel="noopener noreferrer" class="block break-all text-xs text-muted underline underline-offset-4">Mở luồng riêng: {{ streamUrl }}</a>
        </div>
        <CameraFeed
          :key="cameraAttempt"
          :stream-url="streamUrl"
          :keypoints="streamUrl ? null : r?.keypoints ?? null"
          :status="r?.status ?? 'away'"
          :neck-angle="streamUrl ? null : r?.neck_angle_deg ?? null"
          :paused="paused"
          :resolution="device.camera.resolution"
          :fps="device.camera.fps"
        />
        <p class="mt-4 text-xs leading-relaxed text-muted">
          {{ streamUrl ? 'Ảnh được lấy trực tiếp từ ESP32-CAM. Chưa có AI phân tích ảnh thật; các kết luận, số đo, biểu đồ và điều khiển bên dưới vẫn là mô phỏng.' : 'Khung xương, kết luận và số đo hiện là dữ liệu mô phỏng. Camera thật sẽ hiển thị khi tìm thấy thiết bị hoặc khi bạn kết nối thủ công.' }}
        </p>
      </BentoCell>

      <!-- Verdict + LED + session -->
      <div class="grid content-start gap-px bg-line">
        <div class="bg-surface p-8">
          <p class="eyebrow">Kết luận hiện tại</p>
          <div class="mt-4 flex items-start gap-4">
            <span
              class="mt-1 size-3 shrink-0 rounded-md"
              :class="!r ? 'bg-line' : r.status === 'bad' || sittingOver ? 'bg-alert' : r.environment === 'poor' ? 'bg-ink' : 'bg-safe'"
            />
            <div>
              <p class="text-xl font-semibold tracking-tight text-ink" aria-live="polite">{{ verdict.title }}</p>
              <p class="mt-1 text-sm text-muted">{{ verdict.text }}</p>
            </div>
          </div>
        </div>

        <div class="bg-surface p-8">
          <p class="eyebrow mb-4">Đèn trên thiết bị</p>
          <LedIndicator :color="r?.led ?? 'off'" size="lg" />
        </div>

        <div class="bg-surface p-8">
          <div class="flex items-baseline justify-between">
            <p class="eyebrow">Thời gian ngồi liên tục</p>
            <button class="text-xs font-medium text-muted underline-offset-4 hover:text-ink hover:underline" @click="resetSession">Đặt lại</button>
          </div>
          <p class="num mt-3 text-3xl font-semibold tracking-tight" :class="sittingOver ? 'text-alert' : 'text-ink'">{{ fmtClock(r?.sitting_seconds ?? 0) }}</p>
          <div class="mt-4 h-1.5 bg-subtle">
            <div class="h-full transition-[width] duration-500" :class="sittingOver ? 'bg-alert' : 'bg-ink'" :style="{ width: `${sittingPct}%` }" />
          </div>
          <p class="mt-2 text-xs text-muted">Nhắc đứng dậy sau {{ T.sitting_max_minutes }} phút</p>
        </div>
      </div>
    </section>

    <!-- Measurements -->
    <section class="bento grid-cols-1 sm:grid-cols-2 xl:grid-cols-4" aria-label="Số đo hiện tại">
      <div class="p-8"><MetricBar label="Góc cổ" :value="r?.neck_angle_deg ?? null" unit="°" :max="45" :threshold="T.neck_angle_max_deg" hint="Camera" /></div>
      <div class="p-8"><MetricBar label="Độ lệch vai" :value="r ? Math.abs(r.shoulder_tilt_deg) : null" unit="°" :max="20" :threshold="T.shoulder_tilt_max_deg" hint="Camera" /></div>
      <div class="p-8">
        <MetricBar label="Khoảng cách" :value="r?.distance_cm ?? null" unit="cm" :max="100" :threshold="T.distance_min_cm" bad-when="below" hint="Cảm biến siêu âm" />
      </div>
      <div class="p-8"><MetricBar label="Ánh sáng" :value="r?.brightness ?? null" unit="" :max="255" :threshold="T.brightness_min" bad-when="below" hint="Độ sáng ảnh 0–255" /></div>
    </section>

    <section class="bento grid-cols-1 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <BentoCell eyebrow="60 giây gần nhất" title="Góc cổ theo thời gian">
        <LineChart :points="neckSeries" unit="°" :threshold="T.neck_angle_max_deg" :height="200" summary="Góc cổ trong 60 giây gần nhất" />
      </BentoCell>

      <BentoCell eyebrow="Pan-Tilt · 2× SG90" title="Điều khiển camera">
        <PanTiltControl v-model:pan="pan" v-model:tilt="tilt" />
        <div class="mt-8 flex items-center justify-between gap-4 border-t border-line pt-6">
          <div>
            <p class="text-sm font-medium text-ink">Còi chíp nhắc nhở</p>
            <p class="text-xs text-muted">Kêu khi LED chuyển đỏ</p>
          </div>
          <ToggleSwitch v-model="buzzer" label="Bật còi chíp" />
        </div>
        <div class="mt-6 flex flex-wrap gap-3">
          <button class="btn-primary" @click="applyServo">Áp dụng góc</button>
          <button class="btn-secondary" :disabled="!buzzer" @click="testBuzzer"><AppIcon name="volume" :size="16" /> Thử còi</button>
        </div>
      </BentoCell>
    </section>
  </div>
</template>
