<script setup lang="ts">
import { computed, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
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
import { fmtClock } from '@/utils/format'

const toast = useToastStore()
const device = mockDevice()
const { reading: r, history, paused, source, device: liveDevice, resetSession } = useLiveStream({ historySize: 60 })
const isAi = computed(() => source.value === 'ai' && r.value?.source === 'ai')

const { cameras, error: discoveryError, listening, port: discoveryPort, checked } = useCameraDiscovery()
// Last camera IP typed on this browser (e.g. 127.0.0.1 for the local camera bridge)
const IP_KEY = 'aiot.cameraIp'
function loadIp(): string {
  try {
    return window.localStorage.getItem(IP_KEY) ?? ''
  } catch {
    return ''
  }
}
function saveIp(ip: string): void {
  try {
    if (ip) window.localStorage.setItem(IP_KEY, ip)
    else window.localStorage.removeItem(IP_KEY)
  } catch {
    /* storage unavailable: nothing to remember */
  }
}
const savedIp = loadIp()
const connectionMode = ref<'auto' | 'manual'>(savedIp ? 'manual' : 'auto')
const autoConnect = ref(true)
const selectedCameraId = ref('')
const autoCamera = computed(() => {
  if (!listening.value || discoveryError.value) return null
  if (selectedCameraId.value) return cameras.value.find((camera) => camera.id === selectedCameraId.value) ?? null
  return cameras.value.length === 1 ? cameras.value[0] ?? null : null
})
const cameraIp = ref(savedIp)
const manualCameraIp = ref(savedIp)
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
  saveIp(ip)
  cameraAttempt.value += 1
  paused.value = false
}

function disconnectCamera(): void {
  if (connectionMode.value === 'auto') autoConnect.value = false
  else {
    manualCameraIp.value = ''
    saveIp('')
  }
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
  if (v.ai) {
    const s = v.ai.status
    if (s === 'no_person') return { title: 'Không thấy người dùng', text: 'Hãy ngồi vào giữa khung hình camera.' }
    if (s === 'unknown') return { title: 'Chưa nhìn rõ', text: 'Camera chưa thấy rõ mũi và hai vai. Chỉnh lại góc camera hoặc ánh sáng.' }
    if (s === 'slumped') return { title: 'Nghi gục xuống bàn', text: 'Đầu thấp hơn vai bất thường. Nếu kéo dài 30 giây, hệ thống báo khẩn cấp.' }
    if (s === 'bad') return { title: 'Bạn đang cúi đầu hoặc gù lưng', text: 'Ngồi thẳng lưng, đưa đầu về sau, nâng màn hình ngang tầm mắt.' }
  }
  if (v.status === 'away') return { title: 'Không thấy người dùng', text: 'Hãy ngồi vào giữa khung hình camera.' }
  if (v.status === 'bad') {
    if (v.neck_angle_deg > T.neck_angle_max_deg) return { title: 'Bạn đang cúi đầu', text: 'Nâng màn hình ngang tầm mắt, kéo cằm về sau.' }
    return { title: 'Vai đang lệch', text: 'Thả lỏng vai, giữ hai vai ngang nhau.' }
  }
  if (sittingOver.value) return { title: 'Đến lúc đứng dậy', text: `Bạn đã ngồi hơn ${T.sitting_max_minutes} phút. Vận động 3–5 phút.` }
  if (v.environment === 'poor') return { title: 'Thiếu ánh sáng', text: 'Bật thêm đèn để camera nhận diện chính xác.' }
  return { title: 'Tư thế tốt', text: 'Giữ nguyên nhé.' }
})

async function claimLive(): Promise<void> {
  if (!liveDevice.value) return
  try {
    await iotApi.claimDevice(liveDevice.value.id)
    toast.success('Đã gắn thiết bị. Từ giờ dữ liệu và cảnh báo được lưu cho tài khoản của bạn.')
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
async function calibrateNow(): Promise<void> {
  try {
    toast.info(await iotApi.calibrate())
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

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
        <span class="text-xs text-muted">Số đo tư thế: {{ isAi ? 'AI (MediaPipe)' : 'mô phỏng' }}</span>
        <button class="btn-secondary" @click="togglePause">
          <AppIcon :name="paused ? 'play' : 'pause'" :size="16" /> {{ paused ? 'Tiếp tục' : 'Tạm dừng' }}
        </button>
      </template>
    </PageHeader>

    <div v-if="liveDevice && !liveDevice.owned" class="flex flex-wrap items-center justify-between gap-4 rounded-md border border-alert/40 bg-surface px-6 py-4">
      <p class="text-sm text-ink">
        <span class="font-medium">{{ liveDevice.name }}</span> đang gửi dữ liệu nhưng chưa gắn với tài khoản nào: kết quả chỉ hiện trực tiếp, chưa được lưu.
      </p>
      <button class="btn-primary" @click="claimLive">Gắn vào tài khoản của tôi</button>
    </div>

    <section class="bento grid-cols-1 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <!-- Camera -->
      <BentoCell eyebrow="ESP32-CAM" :title="streamUrl ? 'Camera trực tiếp' : 'Khung xương tư thế · Mô phỏng'">
        <template #actions>
          <span v-if="isAi && r?.ai" class="num text-xs text-muted">AI · {{ Math.round(r.ai.fps) }} fps · {{ Math.round(r.ai.inference_ms) }} ms · tin cậy {{ Math.round(r.confidence * 100) }}%</span>
          <span v-else-if="!streamUrl" class="num text-xs text-muted">Độ tin cậy mô phỏng {{ r ? Math.round(r.confidence * 100) : '—' }}%</span>
        </template>
        <div class="mb-6 space-y-4">
          <div class="flex flex-wrap gap-4 text-sm" role="group" aria-label="Cách kết nối camera">
            <label class="flex items-center gap-2"><input v-model="connectionMode" type="radio" value="auto" name="camera-mode" /> Tự tìm camera</label>
            <label class="flex items-center gap-2"><input v-model="connectionMode" type="radio" value="manual" name="camera-mode" /> Nhập IP thủ công</label>
          </div>
          <div v-if="connectionMode === 'auto'" class="space-y-4">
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
          :keypoints="streamUrl && !isAi ? null : r?.keypoints ?? null"
          :status="r?.status ?? 'away'"
          :neck-angle="streamUrl && !isAi ? null : isAi && !r?.ai?.ear_in_frame ? null : r?.neck_angle_deg ?? null"
          :paused="paused"
          :resolution="device.camera.resolution"
          :fps="device.camera.fps"
        />
        <p v-if="isAi && r?.ai" class="mt-4 text-xs leading-relaxed text-muted">
          Khung xương, kết luận và số đo do AI (MediaPipe Pose) tính trên luồng camera{{ streamUrl ? ' này' : '' }}.
          <template v-if="r.ai.truth_label"> Nhãn thật của đoạn video đang phát: <span class="font-medium text-ink">{{ r.ai.truth_label }}</span>.</template>
          <template v-if="!streamUrl"> Kết nối camera ở trên để xem hình.</template>
        </p>
        <p v-else class="mt-4 text-xs leading-relaxed text-muted">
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
          <dl v-if="isAi && r?.ai" class="mt-6 grid grid-cols-2 gap-x-6 gap-y-3 border-t border-line pt-6 text-xs">
            <dt class="text-muted">Mũi so với vai</dt>
            <dd class="num text-right" :class="r.ai.nose_rel !== null && r.ai.nose_limit !== null && r.ai.nose_rel > r.ai.nose_limit ? 'text-alert' : 'text-ink'">
              {{ r.ai.nose_rel?.toFixed(2) ?? '—' }} / ngưỡng {{ r.ai.nose_limit?.toFixed(2) ?? '—' }}
            </dd>
            <dt class="text-muted">Hiệu chỉnh</dt>
            <dd class="text-right text-ink">
              {{ r.ai.calibrated ? 'Đã hiệu chỉnh' : 'Chưa (dùng ngưỡng mặc định)' }}
              <button v-if="liveDevice?.owned" class="ml-2 font-medium underline underline-offset-4" @click="calibrateNow">Hiệu chỉnh</button>
            </dd>
            <dt class="text-muted">Cảnh báo đang bật</dt>
            <dd class="text-right" :class="r.ai.active_alerts.length ? 'text-alert' : 'text-ink'">{{ r.ai.active_alerts.length ? r.ai.active_alerts.join(', ') : 'Không' }}</dd>
            <dt class="text-muted">Còi</dt>
            <dd class="text-right text-ink">{{ r.ai.buzzer === 'off' ? 'Tắt' : r.ai.buzzer === 'beep' ? 'Bíp ngắt quãng' : 'Kêu liên tục' }}</dd>
          </dl>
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
      <div class="p-8">
        <MetricBar
          label="Góc cổ"
          :value="isAi && !r?.ai?.ear_in_frame ? null : r?.neck_angle_deg ?? null"
          unit="°"
          :max="isAi ? 90 : 45"
          :threshold="r?.ai?.neck_limit_deg ?? T.neck_angle_max_deg"
          :hint="isAi && !r?.ai?.ear_in_frame ? 'Không thấy tai trong khung hình' : 'Camera'"
        />
      </div>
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
