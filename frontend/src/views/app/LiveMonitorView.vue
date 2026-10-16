<script setup lang="ts">
import { computed, ref } from 'vue'
import LineChart from '@/components/charts/LineChart.vue'
import CameraFeed from '@/components/iot/CameraFeed.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import MetricBar from '@/components/iot/MetricBar.vue'
import PanTiltControl from '@/components/iot/PanTiltControl.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useLiveStream } from '@/composables/useLiveStream'
import { DEFAULT_THRESHOLDS as T, mockDevice } from '@/mocks/iot'
import { useToastStore } from '@/stores/toast'
import { fmtClock } from '@/utils/format'

const toast = useToastStore()
const device = mockDevice()
const { reading: r, history, paused, resetSession } = useLiveStream({ historySize: 60 })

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
    <PageHeader eyebrow="Thời gian thực" title="Giám sát trực tiếp" :description="`${device.name} · ${device.ip} · ${device.firmware}`">
      <template #actions>
        <StatusBadge :kind="device.status" />
        <button class="btn-secondary" @click="togglePause">
          <AppIcon :name="paused ? 'play' : 'pause'" :size="16" /> {{ paused ? 'Tiếp tục' : 'Tạm dừng' }}
        </button>
      </template>
    </PageHeader>

    <section class="bento grid-cols-1 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <!-- Camera -->
      <BentoCell eyebrow="ESP32-CAM" title="Khung xương tư thế">
        <template #actions>
          <span class="num text-xs text-muted">Độ tin cậy {{ r ? Math.round(r.confidence * 100) : '—' }}%</span>
        </template>
        <CameraFeed
          :keypoints="r?.keypoints ?? null"
          :status="r?.status ?? 'away'"
          :neck-angle="r?.neck_angle_deg ?? null"
          :paused="paused"
          :resolution="device.camera.resolution"
          :fps="device.camera.fps"
        />
        <p class="mt-4 text-xs leading-relaxed text-muted">
          Đường xanh dương là khung xương do mô hình AI ước lượng từ ảnh. Khớp cổ đổi màu theo kết luận. Hiện đang là dữ liệu mô phỏng; khi có luồng MJPEG thật từ ESP32-CAM thì ảnh camera sẽ hiển thị phía dưới khung xương.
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
        <LineChart :points="neckSeries" unit="°" :threshold="T.neck_angle_max_deg" :height="200" aria-label="Góc cổ trong 60 giây gần nhất" />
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
