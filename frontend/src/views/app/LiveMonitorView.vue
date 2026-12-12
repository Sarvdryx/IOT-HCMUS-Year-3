<!-- Trang Giám sát trực tiếp: camera, tư thế hiện tại, điều khiển servo, số đo và Pomodoro nhắc đứng dậy. -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import CameraFeed from '@/components/iot/CameraFeed.vue'
import DeviceServoControl from '@/components/iot/DeviceServoControl.vue'
import MetricBar from '@/components/iot/MetricBar.vue'
import PomodoroTimer from '@/components/iot/PomodoroTimer.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import { useLiveStream } from '@/composables/useLiveStream'
import { DEFAULT_THRESHOLDS } from '@/constants/iot'
import { useToastStore } from '@/stores/toast'
import type { MonitorSettings } from '@/types/iot'

const toast = useToastStore()
const { reading: r, paused, source, device: liveDevice, relayPort } = useLiveStream()
const isAi = computed(() => source.value === 'ai' && r.value?.source === 'ai')

const isHttps = window.location.protocol === 'https:'
const streamUrl = computed(() =>
  relayPort.value && !isHttps ? `http://${window.location.hostname}:${relayPort.value}/stream` : null,
)

const today = new Date().toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' })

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
const neckLimit = computed(() => r.value?.ai?.neck_limit_deg ?? T.value.neck_angle_max_deg)

onMounted(async () => {
  try {
    settings.value = await iotApi.settings()
  } catch {
  }
})

const sittingOver = computed(() => (r.value?.sitting_seconds ?? 0) > T.value.sitting_max_minutes * 60)

// Kết luận hiện tại, kèm tone màu: safe, alert hoặc neutral.
const verdict = computed<{ title: string; text: string; tone: 'safe' | 'alert' | 'neutral' }>(() => {
  const v = r.value
  if (!v) return { title: 'Đang kết nối thiết bị…', text: '', tone: 'neutral' }
  if (v.ai) {
    const s = v.ai.status
    if (v.ai.close_up) return { title: 'Bạn đang ở quá gần camera', text: `Ngồi lùi ra, cách thiết bị ít nhất ${T.value.distance_min_cm} cm`, tone: 'alert' }
    if (s === 'no_person') return { title: 'Không thấy bạn', text: 'Hãy ngồi vào giữa khung hình camera', tone: 'neutral' }
    if (s === 'unknown') return { title: 'Chưa nhìn rõ', text: 'Chỉnh lại góc camera hoặc ánh sáng để thấy rõ mũi và hai vai', tone: 'neutral' }
    if (s === 'slumped') return { title: 'Nghi gục xuống bàn', text: `Nếu kéo dài ${settings.value?.slump_sos_s ?? 30} giây, hệ thống báo khẩn cấp`, tone: 'alert' }
    if (s === 'bad') return { title: 'Bạn đang cúi đầu hoặc gù lưng', text: 'Ngồi thẳng lưng, đưa đầu về sau, nâng màn hình ngang tầm mắt', tone: 'alert' }
    if (v.ai.active_alerts.includes('drowsy')) return { title: 'Có vẻ bạn đang buồn ngủ', text: 'Đứng dậy, rửa mặt hoặc nghỉ vài phút', tone: 'alert' }
  }
  if (v.status === 'away') return { title: 'Không thấy bạn', text: 'Hãy ngồi vào giữa khung hình camera', tone: 'neutral' }
  if (v.status === 'bad') {
    if (v.neck_angle_deg > neckLimit.value) return { title: 'Bạn đang cúi đầu', text: 'Nâng màn hình ngang tầm mắt, kéo cằm về sau', tone: 'alert' }
    return { title: 'Vai đang lệch', text: 'Thả lỏng vai, giữ hai vai ngang nhau', tone: 'alert' }
  }
  if (sittingOver.value) return { title: 'Đến lúc đứng dậy', text: `Bạn đã ngồi hơn ${T.value.sitting_max_minutes} phút. Vận động 3–5 phút`, tone: 'alert' }
  if (v.environment === 'poor') return { title: 'Thiếu ánh sáng', text: 'Bật thêm đèn để camera nhận diện chính xác', tone: 'neutral' }
  return { title: 'Tư thế tốt', text: 'Giữ nguyên nhé', tone: 'safe' }
})
const TONE_TEXT = { safe: 'text-safe', alert: 'text-alert', neutral: 'text-ink' } as const

// Nhận thiết bị đang phát trực tiếp.
async function claimLive(): Promise<void> {
  if (!liveDevice.value) return
  try {
    await iotApi.claimDevice(liveDevice.value.id)
    toast.success('Đã gắn thiết bị. Từ giờ dữ liệu và cảnh báo được lưu cho tài khoản của bạn')
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader :eyebrow="today" title="Giám sát trực tiếp" :description="liveDevice ? liveDevice.name : 'Chưa có thiết bị trực tuyến'">
      <template #actions>
        <button class="btn-secondary" @click="paused = !paused">
          <AppIcon :name="paused ? 'play' : 'pause'" :size="16" /> {{ paused ? 'Tiếp tục' : 'Tạm dừng' }}
        </button>
      </template>
    </PageHeader>

    <div v-if="liveDevice && !liveDevice.owned" class="flex flex-wrap items-center justify-between gap-4 rounded-md border border-alert/40 bg-surface px-8 py-5">
      <p class="text-sm text-ink">
        <span class="font-medium">{{ liveDevice.name }}</span> chưa gắn với tài khoản nào: kết quả chỉ hiện trực tiếp, chưa được lưu
      </p>
      <button class="btn-primary" @click="claimLive">Gắn vào tài khoản của tôi</button>
    </div>

    <section class="bento grid-cols-1 lg:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
      <div class="grid content-start gap-px bg-line">
        <div class="bg-surface p-4">
          <div class="mb-3 flex items-center justify-between gap-4 px-1">
            <p class="eyebrow">{{ streamUrl ? 'Camera · Trực tiếp' : isAi ? 'Camera · Khung xương AI' : 'Camera · Mô phỏng' }}</p>
            <span v-if="isAi && r?.ai" class="num text-xs text-muted">{{ Math.round(r.ai.fps) }} fps · tin cậy {{ Math.round(r.confidence * 100) }}%</span>
          </div>
          <FormAlert v-if="relayPort && isHttps" class="mb-3">Trang HTTPS không nhúng được luồng camera HTTP. Hãy mở giao diện bằng HTTP trong mạng nội bộ</FormAlert>
          <CameraFeed
            :stream-url="streamUrl"
            :keypoints="streamUrl && !isAi ? null : r?.keypoints ?? null"
            :status="r?.status ?? 'away'"
            :neck-angle="streamUrl && !isAi ? null : isAi && !r?.ai?.ear_in_frame ? null : r?.neck_angle_deg ?? null"
            :paused="paused"
            :fps="isAi && r?.ai ? Math.round(r.ai.fps) : undefined"
          />
          <p v-if="!isAi" class="mt-3 px-1 text-xs text-muted">Đang hiện dữ liệu mô phỏng. Kết quả AI tự hiện khi thiết bị gửi dữ liệu</p>
        </div>
        <div class="grid grid-cols-1 gap-px bg-line sm:grid-cols-2" aria-label="Số đo hiện tại">
          <div class="bg-surface px-8 py-5">
            <MetricBar
              label="Góc cổ"
              :value="isAi && !r?.ai?.ear_in_frame ? null : r?.neck_angle_deg ?? null"
              unit="°"
              :digits="1"
              :max="isAi ? 90 : 45"
              :threshold="neckLimit"
              hint="Camera"
              :empty-hint="isAi && r && !r.ai?.ear_in_frame ? 'Không thấy tai' : undefined"
            />
          </div>
          <div class="bg-surface px-8 py-5">
            <MetricBar label="Độ lệch vai" :value="r ? Math.abs(r.shoulder_tilt_deg) : null" unit="°" :digits="1" :max="20" :threshold="T.shoulder_tilt_max_deg" hint="Camera" />
          </div>
          <div class="bg-surface px-8 py-5">
            <MetricBar label="Khoảng cách" :value="r?.distance_cm ?? null" unit="cm" :max="100" :threshold="T.distance_min_cm" bad-when="below" hint="Siêu âm" />
          </div>
          <div class="bg-surface px-8 py-5">
            <MetricBar label="Ánh sáng" :value="r?.brightness ?? null" unit="/255" :max="255" :threshold="T.brightness_min" bad-when="below" hint="Camera" />
          </div>
        </div>
      </div>

      <div class="grid grid-rows-[auto_1fr] gap-px bg-line">
        <div class="flex items-start gap-4 bg-surface p-8">
          <span class="mt-2.5 size-3 shrink-0 rounded-md" :class="verdict.tone === 'safe' ? 'bg-safe' : verdict.tone === 'alert' ? 'bg-alert' : 'bg-line'" />
          <div>
            <p class="eyebrow">Tư thế hiện tại</p>
            <p class="mt-2 text-2xl font-semibold tracking-tight" :class="TONE_TEXT[verdict.tone]" aria-live="polite">{{ verdict.title }}</p>
            <p v-if="verdict.text" class="mt-1 text-sm leading-relaxed text-muted">{{ verdict.text }}</p>
          </div>
        </div>

        <BentoCell title="Điều khiển servo chỉnh góc camera" class="bg-surface">
          <DeviceServoControl v-if="liveDevice?.owned" :key="liveDevice.id" :device-id="liveDevice.id" large />
          <p v-else class="text-sm text-muted">{{ liveDevice ? 'Gắn thiết bị vào tài khoản để xoay camera' : 'Chưa có thiết bị trực tuyến' }}</p>
        </BentoCell>
      </div>
    </section>

    <section class="bento grid-cols-1">
      <BentoCell title="Pomodoro: nhắc đứng dậy theo chu kỳ">
        <PomodoroTimer
          :device-online="!!liveDevice?.owned"
          :buzzer-enabled="settings?.buzzer_enabled ?? false"
          :live="isAi"
          :reading="r"
          :min-distance="T.distance_min_cm"
          :min-brightness="T.brightness_min"
        />
      </BentoCell>
    </section>
  </div>
</template>
