<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import LineChart from '@/components/charts/LineChart.vue'
import CameraFeed from '@/components/iot/CameraFeed.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import MetricBar from '@/components/iot/MetricBar.vue'
import DeviceServoControl from '@/components/iot/DeviceServoControl.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useLiveStream } from '@/composables/useLiveStream'
import { ALERT_LABEL, DEFAULT_THRESHOLDS } from '@/constants/iot'
import { useToastStore } from '@/stores/toast'
import type { AlertType, MonitorSettings } from '@/types/iot'
import { fmtClock } from '@/utils/format'

const toast = useToastStore()
const { reading: r, history, paused, source, device: liveDevice, relayPort, resetSession } = useLiveStream({ historySize: 60 })
const isAi = computed(() => source.value === 'ai' && r.value?.source === 'ai')

// The edge worker keeps the only link to the ESP32-CAM (it serves one viewer at a time) and
// re-serves the frames on the machine running the backend; the page opens that relay by itself.
const isHttps = window.location.protocol === 'https:'
const streamUrl = computed(() =>
  relayPort.value && !isHttps ? `http://${window.location.hostname}:${relayPort.value}/stream` : null,
)

// The user's own thresholds (Settings page); the report defaults until they are loaded.
const settings = ref<MonitorSettings | null>(null)
const T = computed(() => {
  const s = settings.value
  return {
    neck_angle_max_deg: s?.neck_max_deg ?? DEFAULT_THRESHOLDS.neck_angle_max_deg,
    shoulder_tilt_max_deg: DEFAULT_THRESHOLDS.shoulder_tilt_max_deg,
    distance_min_cm: s?.too_close_cm ?? DEFAULT_THRESHOLDS.distance_min_cm,
    sitting_max_minutes: s?.sit_max_min ?? DEFAULT_THRESHOLDS.sitting_max_minutes,
    brightness_min: s?.dark_brightness ?? DEFAULT_THRESHOLDS.brightness_min,
  }
})
// After calibration the worker's own limit (baseline + delta) is the one that counts.
const neckLimit = computed(() => r.value?.ai?.neck_limit_deg ?? T.value.neck_angle_max_deg)

async function loadSettings(): Promise<void> {
  try {
    settings.value = await iotApi.settings()
  } catch {
    // keep the defaults; the page still works without them
  }
}
onMounted(loadSettings)

const savingBuzzer = ref(false)
const buzzer = computed({
  get: () => settings.value?.buzzer_enabled ?? true,
  set: (on: boolean) => void saveBuzzer(on),
})
async function saveBuzzer(on: boolean): Promise<void> {
  const prev = settings.value
  if (!prev) return
  savingBuzzer.value = true
  settings.value = { ...prev, buzzer_enabled: on }
  try {
    settings.value = await iotApi.saveSettings({ ...prev, buzzer_enabled: on })
    toast.success(on ? 'Đã bật còi chíp.' : 'Đã tắt còi chíp. Đèn vẫn báo bình thường.')
  } catch (err) {
    settings.value = prev
    toast.error(getErrorMessage(err))
  } finally {
    savingBuzzer.value = false
  }
}

const sittingPct = computed(() => (r.value ? Math.min(100, (r.value.sitting_seconds / (T.value.sitting_max_minutes * 60)) * 100) : 0))
const sittingOver = computed(() => (r.value?.sitting_seconds ?? 0) > T.value.sitting_max_minutes * 60)
const neckSeries = computed(() =>
  history.value.map((h, i) => ({ label: i === history.value.length - 1 ? 'bây giờ' : `-${history.value.length - 1 - i}s`, value: h.neck_angle_deg })),
)
const verdict = computed(() => {
  const v = r.value
  if (!v) return { title: 'Đang kết nối thiết bị…', text: '' }
  if (v.ai) {
    const s = v.ai.status
    if (v.ai.close_up) return { title: 'Bạn đang ở quá gần camera', text: `Camera không thấy đủ vai và đầu. Ngồi lùi ra, cách thiết bị ít nhất ${T.value.distance_min_cm} cm.` }
    if (s === 'no_person') return { title: 'Không thấy người dùng', text: 'Hãy ngồi vào giữa khung hình camera.' }
    if (s === 'unknown') return { title: 'Chưa nhìn rõ', text: 'Camera chưa thấy rõ mũi và hai vai. Chỉnh lại góc camera hoặc ánh sáng.' }
    if (s === 'slumped') return { title: 'Nghi gục xuống bàn', text: `Đầu thấp hơn vai hoặc úp xuống bàn. Nếu kéo dài ${settings.value?.slump_sos_s ?? 30} giây, hệ thống báo khẩn cấp.` }
    if (s === 'bad') return { title: 'Bạn đang cúi đầu hoặc gù lưng', text: 'Ngồi thẳng lưng, đưa đầu về sau, nâng màn hình ngang tầm mắt.' }
    if (v.ai.active_alerts.includes('drowsy')) return { title: 'Có vẻ bạn đang buồn ngủ', text: 'Đầu gật gù nhiều lần trong một phút. Đứng dậy, rửa mặt hoặc nghỉ vài phút.' }
  }
  if (v.status === 'away') return { title: 'Không thấy người dùng', text: 'Hãy ngồi vào giữa khung hình camera.' }
  if (v.status === 'bad') {
    if (v.neck_angle_deg > neckLimit.value) return { title: 'Bạn đang cúi đầu', text: 'Nâng màn hình ngang tầm mắt, kéo cằm về sau.' }
    return { title: 'Vai đang lệch', text: 'Thả lỏng vai, giữ hai vai ngang nhau.' }
  }
  if (sittingOver.value) return { title: 'Đến lúc đứng dậy', text: `Bạn đã ngồi hơn ${T.value.sitting_max_minutes} phút. Vận động 3–5 phút.` }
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
const testingBuzzer = ref(false)
async function testBuzzer(): Promise<void> {
  testingBuzzer.value = true
  try {
    toast.info(await iotApi.buzzerTest())
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    window.setTimeout(() => (testingBuzzer.value = false), 2000)
  }
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Thời gian thực" title="Giám sát trực tiếp" :description="streamUrl ? `Camera ESP32-CAM qua máy chạy AI · ${liveDevice?.name ?? ''}` : 'Đang chờ edge worker tìm thấy ESP32-CAM'">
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

    <section class="bento grid-cols-1 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <!-- Camera -->
      <BentoCell eyebrow="ESP32-CAM" :title="streamUrl ? 'Camera trực tiếp' : 'Khung xương tư thế · Mô phỏng'">
        <template #actions>
          <span v-if="isAi && r?.ai" class="num text-xs text-muted"><template v-if="r.ai.camera_fps">Camera {{ Math.round(r.ai.camera_fps) }} fps · </template>AI · {{ Math.round(r.ai.fps) }} fps · {{ Math.round(r.ai.inference_ms) }} ms · tin cậy {{ Math.round(r.confidence * 100) }}%</span>
          <span v-else-if="!streamUrl" class="num text-xs text-muted">Độ tin cậy mô phỏng {{ r ? Math.round(r.confidence * 100) : '—' }}%</span>
        </template>
        <FormAlert v-if="relayPort && isHttps" class="mb-6">Trang HTTPS không nhúng được luồng camera HTTP của máy chạy AI. Hãy mở giao diện bằng HTTP trong mạng nội bộ.</FormAlert>
        <CameraFeed
          :stream-url="streamUrl"
          :keypoints="streamUrl && !isAi ? null : r?.keypoints ?? null"
          :status="r?.status ?? 'away'"
          :neck-angle="streamUrl && !isAi ? null : isAi && !r?.ai?.ear_in_frame ? null : r?.neck_angle_deg ?? null"
          :paused="paused"
          :fps="isAi && r?.ai ? Math.round(r.ai.fps) : undefined"
        />
        <p v-if="isAi && r?.ai" class="mt-4 text-xs leading-relaxed text-muted">
          Khung xương, kết luận và số đo do AI (MediaPipe Pose) tính trên luồng camera{{ streamUrl ? ' này' : '' }}.
          <template v-if="r.ai.truth_label"> Nhãn thật của đoạn video đang phát: <span class="font-medium text-ink">{{ r.ai.truth_label }}</span>.</template>
          <template v-if="!streamUrl"> Worker đang chạy không kèm relay ảnh (--serve 0) nên chỉ hiện khung xương.</template>
        </p>
        <p v-else class="mt-4 text-xs leading-relaxed text-muted">
          Khung xương, kết luận và số đo hiện là dữ liệu mô phỏng. Camera và kết quả AI tự hiện khi edge worker tìm thấy ESP32-CAM (start_dev.bat).
        </p>
      </BentoCell>

      <!-- Verdict · LED · sitting time · camera aiming -->
      <div class="grid content-start gap-px bg-line">
        <div class="bg-surface p-8">
          <div class="flex items-baseline justify-between gap-4">
            <p class="eyebrow">Kết luận hiện tại</p>
            <button
              v-if="isAi && liveDevice?.owned"
              class="text-xs font-medium text-muted underline-offset-4 hover:text-ink hover:underline"
              @click="calibrateNow"
            >
              {{ r?.ai?.calibrated ? 'Hiệu chỉnh lại' : 'Hiệu chỉnh' }}
            </button>
          </div>
          <div class="mt-4 flex items-start gap-4">
            <span
              class="mt-1.5 size-3 shrink-0 rounded-md"
              :class="!r ? 'bg-line' : r.status === 'bad' || sittingOver ? 'bg-alert' : r.environment === 'poor' ? 'bg-ink' : 'bg-safe'"
            />
            <div>
              <p class="text-xl font-semibold tracking-tight text-ink" aria-live="polite">{{ verdict.title }}</p>
              <p class="mt-1 text-sm text-muted">{{ verdict.text }}</p>
            </div>
          </div>
          <div class="mt-6 grid grid-cols-2 gap-6 border-t border-line pt-6">
            <div>
              <p class="eyebrow mb-3">Đèn trên thiết bị</p>
              <LedIndicator :color="r?.led ?? 'off'" />
            </div>
            <div>
              <div class="flex items-baseline justify-between gap-2">
                <p class="eyebrow">Ngồi liên tục</p>
                <button class="text-xs font-medium text-muted underline-offset-4 hover:text-ink hover:underline" @click="resetSession">Đặt lại</button>
              </div>
              <p class="num mt-2 text-2xl font-semibold tracking-tight" :class="sittingOver ? 'text-alert' : 'text-ink'">{{ fmtClock(r?.sitting_seconds ?? 0) }}</p>
              <div class="mt-3 h-1.5 bg-subtle">
                <div class="h-full transition-[width] duration-500" :class="sittingOver ? 'bg-alert' : 'bg-ink'" :style="{ width: `${sittingPct}%` }" />
              </div>
              <p class="mt-2 text-xs text-muted">Nhắc sau {{ T.sitting_max_minutes }} phút</p>
            </div>
          </div>
        </div>

        <div class="bg-surface p-8">
          <p class="eyebrow mb-5">Xoay camera</p>
          <DeviceServoControl v-if="liveDevice?.owned" :key="liveDevice.id" :device-id="liveDevice.id" />
          <p v-else class="text-sm text-muted">{{ liveDevice ? 'Gắn thiết bị vào tài khoản để xoay camera.' : 'Chưa có thiết bị trực tuyến.' }}</p>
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
          :threshold="neckLimit"
          :hint="isAi && !r?.ai?.ear_in_frame ? 'Không thấy tai trong khung hình' : 'Camera'"
        />
      </div>
      <div class="p-8"><MetricBar label="Độ lệch vai" :value="r ? Math.abs(r.shoulder_tilt_deg) : null" unit="°" :max="20" :threshold="T.shoulder_tilt_max_deg" hint="Camera" /></div>
      <div class="p-8">
        <MetricBar label="Khoảng cách" :value="r?.distance_cm ?? null" unit="cm" :max="100" :threshold="T.distance_min_cm" bad-when="below" hint="Cảm biến siêu âm" />
      </div>
      <div class="p-8"><MetricBar label="Ánh sáng" :value="r?.brightness ?? null" unit="" :max="255" :threshold="T.brightness_min" bad-when="below" hint="Độ sáng ảnh 0–255" /></div>
    </section>

    <section class="bento grid-cols-1 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <BentoCell eyebrow="60 giây gần nhất" title="Góc cổ theo thời gian">
        <LineChart :points="neckSeries" unit="°" :threshold="neckLimit" :height="200" summary="Góc cổ trong 60 giây gần nhất" />
      </BentoCell>

      <div class="grid content-start gap-px bg-line">
        <BentoCell eyebrow="AI · MediaPipe" title="Chi tiết nhận diện" class="bg-surface">
      <dl v-if="isAi && r?.ai" class="grid grid-cols-2 gap-x-6 gap-y-3 text-xs">
        <dt class="text-muted">Mũi so với vai</dt>
        <dd class="num text-right" :class="r.ai.nose_rel !== null && r.ai.nose_limit !== null && r.ai.nose_rel > r.ai.nose_limit ? 'text-alert' : 'text-ink'">
          {{ r.ai.nose_rel?.toFixed(2) ?? '—' }} / ngưỡng {{ r.ai.nose_limit?.toFixed(2) ?? '—' }}
        </dd>
        <dt class="text-muted">Hiệu chỉnh</dt>
        <dd class="text-right text-ink">{{ r.ai.calibrated ? 'Đã hiệu chỉnh' : 'Chưa (dùng ngưỡng mặc định)' }}</dd>
        <dt class="text-muted">Cảnh báo đang bật</dt>
        <dd class="text-right" :class="r.ai.active_alerts.length ? 'text-alert' : 'text-ink'">{{ r.ai.active_alerts.length ? r.ai.active_alerts.map((a) => ALERT_LABEL[a as AlertType] ?? a).join(', ') : 'Không' }}</dd>
        <dt class="text-muted">Còi</dt>
        <dd class="text-right text-ink">{{ r.ai.buzzer === 'off' ? 'Tắt' : r.ai.buzzer === 'beep' ? 'Bíp ngắt quãng' : 'Kêu liên tục' }}</dd>
      </dl>
          <p v-if="!(isAi && r?.ai)" class="text-sm text-muted">Hiện khi edge worker gửi kết quả AI.</p>
        </BentoCell>
        <BentoCell eyebrow="Thiết bị" title="Còi chíp" class="bg-surface">
          <div class="flex items-center justify-between gap-4">
            <div>
              <p class="text-sm font-medium text-ink">Còi chíp nhắc nhở</p>
              <p class="text-xs text-muted">Bíp khi đèn đỏ quá {{ settings?.buzzer_after_s ?? 15 }} giây</p>
            </div>
            <ToggleSwitch v-model="buzzer" label="Bật còi chíp" :disabled="!settings || savingBuzzer" />
          </div>
          <div class="mt-6 flex flex-wrap gap-3">
            <button class="btn-secondary" :disabled="!buzzer || !liveDevice?.owned || testingBuzzer" @click="testBuzzer"><AppIcon name="volume" :size="16" /> Thử còi</button>
          </div>
        </BentoCell>
      </div>
    </section>
  </div>
</template>
