<!-- Trang Giám sát trực tiếp: camera, tư thế hiện tại, điều khiển servo, số đo và Pomodoro nhắc đứng dậy. -->
<script setup lang="ts">
import { computed, onMounted } from 'vue'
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
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import { useToastStore } from '@/stores/toast'
import { demoSpeed } from '@/utils/demo'

const toast = useToastStore()
const settingsStore = useMonitorSettingsStore()
const { reading: r, paused, connected, live, device: liveDevice, relayPort } = useLiveStream()

const isHttps = window.location.protocol === 'https:'
const streamUrl = computed(() =>
  relayPort.value && !isHttps ? `http://${window.location.hostname}:${relayPort.value}/stream` : null,
)

const today = new Date().toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' })

const settings = computed(() => settingsStore.full)
// Ngưỡng của người dùng, chưa tải xong thì là null.
const T = computed(() => {
  const s = settings.value
  if (!s) return null
  return {
    neck_angle_max_deg: s.neck_max_deg,
    shoulder_tilt_max_deg: s.display.shoulder_tilt_warn_deg,
    distance_min_cm: s.too_close_cm,
    brightness_min: s.dark_brightness,
  }
})
const neckLimit = computed(() => r.value?.ai.neck_limit_deg ?? T.value?.neck_angle_max_deg ?? 0)

onMounted(async () => {
  if (settingsStore.full) return
  await settingsStore.load()
  if (settingsStore.error) toast.error(settingsStore.error)
})

// Kết luận hiện tại, kèm tone màu: safe, alert hoặc neutral. Chỉ báo đỏ khi edge đã bật cảnh báo, giống LED trên thiết bị.
const verdict = computed<{ title: string; text: string; tone: 'safe' | 'alert' | 'neutral' }>(() => {
  const v = r.value
  if (paused.value && !v) return { title: 'Đang tạm dừng', text: 'Bấm Tiếp tục để xem dữ liệu trực tiếp', tone: 'neutral' }
  if (!connected.value) return { title: 'Đang kết nối máy chủ', text: '', tone: 'neutral' }
  if (!v) return { title: 'Chưa có thiết bị trực tuyến', text: 'Bật thiết bị và edge worker, kết quả sẽ tự hiện khi có dữ liệu', tone: 'neutral' }
  const s = v.ai.status
  const on = (a: string) => v.ai.active_alerts.includes(a)
  const hold = settings.value ? `${settings.value.bad_hold_s} giây` : 'vài giây'
  if (on('slumped')) return { title: 'Nghi gục xuống bàn', text: settings.value ? `Nếu kéo dài ${settings.value.slump_sos_s} giây, hệ thống báo khẩn cấp` : 'Nếu kéo dài, hệ thống báo khẩn cấp', tone: 'alert' }
  if (v.ai.close_up || on('too_close')) return { title: 'Bạn đang ở quá gần camera', text: T.value ? `Ngồi lùi ra, cách thiết bị ít nhất ${T.value.distance_min_cm} cm` : 'Ngồi lùi ra xa thiết bị hơn', tone: 'alert' }
  if (s === 'no_person') return { title: 'Không thấy bạn', text: 'Hãy ngồi vào giữa khung hình camera', tone: 'neutral' }
  if (s === 'unknown') return { title: 'Chưa nhìn rõ', text: 'Chỉnh lại góc camera hoặc ánh sáng để thấy rõ mũi và hai vai', tone: 'neutral' }
  if (s === 'slumped') return { title: 'Đầu đang cúi rất thấp', text: 'Nếu giữ nguyên, hệ thống sẽ coi là gục xuống bàn', tone: 'neutral' }
  if (on('bad_posture')) return { title: 'Bạn đang cúi đầu hoặc gù lưng', text: 'Ngồi thẳng lưng, đưa đầu về sau, nâng màn hình ngang tầm mắt', tone: 'alert' }
  if (s === 'bad') return { title: 'Bạn đang hơi cúi đầu', text: `Ngồi thẳng lại, giữ quá ${hold} đèn sẽ chuyển đỏ`, tone: 'neutral' }
  if (on('drowsy')) return { title: 'Có vẻ bạn đang buồn ngủ', text: 'Đứng dậy, rửa mặt hoặc nghỉ vài phút', tone: 'alert' }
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
    <PageHeader :eyebrow="today" title="Giám sát trực tiếp" :description="liveDevice?.name ?? (paused ? 'Đang tạm dừng' : 'Chưa có thiết bị trực tuyến')">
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
            <p class="eyebrow">{{ paused ? 'Camera' : streamUrl ? 'Camera · Trực tiếp' : 'Camera · Khung xương AI' }}</p>
            <span v-if="r" class="num text-xs text-muted">{{ Math.round(r.ai.fps) }} fps · tin cậy {{ Math.round(r.confidence * 100) }}%</span>
          </div>
          <FormAlert v-if="relayPort && isHttps" class="mb-3">Trang HTTPS không nhúng được luồng camera HTTP. Hãy mở giao diện bằng HTTP trong mạng nội bộ</FormAlert>
          <CameraFeed
            :stream-url="streamUrl"
            :keypoints="r?.keypoints ?? null"
            :status="r?.status ?? 'away'"
            :neck-angle="r?.ai.ear_in_frame ? r.neck_angle_deg : null"
            :paused="paused"
            :fps="r ? Math.round(r.ai.fps) : undefined"
          />
          <p v-if="!live && !paused" class="mt-3 px-1 text-xs text-muted">Chưa nhận được dữ liệu từ thiết bị. Kết quả AI tự hiện khi edge worker gửi dữ liệu</p>
        </div>
        <div v-if="T" class="grid grid-cols-1 gap-px bg-line sm:grid-cols-2" aria-label="Số đo hiện tại">
          <div class="bg-surface px-8 py-5">
            <MetricBar
              label="Góc cổ"
              :value="r?.ai.ear_in_frame ? r.neck_angle_deg : null"
              unit="°"
              :digits="1"
              :max="90"
              :threshold="neckLimit"
              hint="Camera"
              :empty-hint="r && !r.ai.ear_in_frame ? 'Không thấy tai' : undefined"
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
          <p v-else-if="paused && !liveDevice" class="text-sm text-muted">Bấm Tiếp tục để kết nối và điều khiển servo</p>
          <p v-else class="text-sm text-muted">{{ liveDevice ? 'Gắn thiết bị vào tài khoản để xoay camera' : 'Chưa có thiết bị trực tuyến' }}</p>
        </BentoCell>
      </div>
    </section>

    <section class="bento grid-cols-1">
      <BentoCell title="Pomodoro: nhắc đứng dậy theo chu kỳ">
        <PomodoroTimer
          v-if="T && settings"
          :device-online="!!liveDevice?.owned"
          :buzzer-enabled="settings?.buzzer_enabled ?? false"
          :live="live"
          :speed="demoSpeed(settings)"
          :rules="settings.pomodoro"
          :reading="r"
          :min-distance="T.distance_min_cm"
          :min-brightness="T.brightness_min"
        />
      </BentoCell>
    </section>
  </div>
</template>
