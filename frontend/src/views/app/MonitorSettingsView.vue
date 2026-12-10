<!-- Trang Cài đặt giám sát: ngưỡng tư thế, còi, SOS, hiệu chỉnh. -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi, type MonitorSettingsInput } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useToastStore } from '@/stores/toast'
import type { MonitorSettings } from '@/types/iot'
import { fmtDateTime } from '@/utils/format'

const toast = useToastStore()
const full = ref<MonitorSettings | null>(null)
const form = ref<MonitorSettingsInput | null>(null)
const saved = ref('')
const saving = ref(false)
const error = ref('')
const calibrating = ref(false)
let pollTimer: number | undefined

// Đổi cài đặt sang dữ liệu form.
function toInput(s: MonitorSettings): MonitorSettingsInput {
  return {
    neck_max_deg: s.neck_max_deg,
    neck_delta_deg: s.neck_delta_deg,
    nose_rel_max: s.nose_rel_max,
    nose_delta: s.nose_delta,
    bad_hold_s: s.bad_hold_s,
    too_close_cm: s.too_close_cm,
    sit_max_min: s.sit_max_min,
    buzzer_after_s: s.buzzer_after_s,
    slump_sos_s: s.slump_sos_s,
    dark_brightness: s.dark_brightness,
    buzzer_enabled: s.buzzer_enabled,
    demo_mode: s.demo_mode,
    sos_email: s.sos_email,
    sos_telegram_chat_id: s.sos_telegram_chat_id,
  }
}
// Tải cài đặt.
function load(s: MonitorSettings): void {
  full.value = s
  form.value = toInput(s)
  saved.value = JSON.stringify(form.value)
}

onMounted(async () => {
  try {
    load(await iotApi.settings())
  } catch (err) {
    error.value = getErrorMessage(err)
  }
})
onBeforeUnmount(() => window.clearTimeout(pollTimer))
const dirty = computed(() => !!form.value && JSON.stringify(form.value) !== saved.value)

// Tên các trường số.
type NumKey = 'bad_hold_s' | 'too_close_cm' | 'sit_max_min' | 'buzzer_after_s' | 'slump_sos_s' | 'dark_brightness' | 'neck_max_deg' | 'neck_delta_deg' | 'nose_rel_max' | 'nose_delta'
// Mô tả một trường số trên form.
interface FieldDef {
  key: NumKey
  label: string
  unit: string
  min: number
  max: number
  step: number
  help: string
}
const GROUPS: { title: string; eyebrow: string; fields: FieldDef[] }[] = [
  {
    eyebrow: 'Tư thế · AI',
    title: 'Ngồi sai',
    fields: [
      { key: 'nose_delta', label: 'Mũi tụt so với lúc ngồi thẳng', unit: 'vai', min: 0.05, max: 0.5, step: 0.005, help: 'Đặc trưng chính. Tính theo bề rộng vai, so với lúc hiệu chỉnh' },
      { key: 'nose_rel_max', label: 'Mũi so với vai (chưa hiệu chỉnh)', unit: 'vai', min: -0.6, max: 0, step: 0.01, help: 'Dùng khi chưa hiệu chỉnh' },
      { key: 'neck_delta_deg', label: 'Góc cổ vượt góc chuẩn', unit: '°', min: 5, max: 40, step: 0.5, help: 'Chỉ xét khi camera thấy tai' },
      { key: 'neck_max_deg', label: 'Góc cổ tối đa (chưa hiệu chỉnh)', unit: '°', min: 10, max: 90, step: 1, help: 'Báo cáo: 30°' },
      { key: 'bad_hold_s', label: 'Thời gian chờ trước khi báo', unit: 'giây', min: 3, max: 60, step: 1, help: 'Chống báo động giả. Báo cáo: 10 giây' },
    ],
  },
  {
    eyebrow: 'Cảm biến · môi trường',
    title: 'Khoảng cách & ánh sáng',
    fields: [
      { key: 'too_close_cm', label: 'Khoảng cách tối thiểu', unit: 'cm', min: 20, max: 150, step: 1, help: 'Gần hơn quá thời gian chờ → LED đỏ (HC-SR04)' },
      { key: 'dark_brightness', label: 'Độ sáng tối thiểu', unit: '/255', min: 0, max: 255, step: 1, help: 'Tối hơn 10 giây → LED vàng. Báo cáo: 40' },
    ],
  },
  {
    eyebrow: 'Nhắc nhở',
    title: 'Ngồi lâu, còi & khẩn cấp',
    fields: [
      { key: 'sit_max_min', label: 'Ngồi liên tục tối đa', unit: 'phút', min: 1, max: 240, step: 1, help: 'Sau đó LED đỏ nhắc đứng dậy. Báo cáo: 45 phút' },
      { key: 'buzzer_after_s', label: 'LED đỏ bao lâu thì bật còi', unit: 'giây', min: 3, max: 120, step: 1, help: 'Báo cáo: 15 giây' },
      { key: 'slump_sos_s', label: 'Gục bao lâu thì báo khẩn cấp', unit: 'giây', min: 10, max: 300, step: 5, help: 'Còi liên tục + email. Báo cáo: 30 giây' },
    ],
  },
]

// Giới hạn giá trị trong khoảng cho phép.
function clampField(f: FieldDef): void {
  if (!form.value) return
  const v = Number(form.value[f.key])
  form.value[f.key] = Number.isFinite(v) ? Math.min(f.max, Math.max(f.min, v)) : f.min
}

// Lưu cài đặt.
async function save(): Promise<void> {
  if (!form.value) return
  saving.value = true
  error.value = ''
  try {
    const body = { ...form.value, sos_email: form.value.sos_email?.trim() || null, sos_telegram_chat_id: null }
    load(await iotApi.saveSettings(body))
    toast.success('Đã lưu. Thiết bị áp dụng trong khoảng 1 giây.')
  } catch (err) {
    error.value = getErrorMessage(err)
  } finally {
    saving.value = false
  }
}
// Đưa ngưỡng về mặc định.
async function reset(): Promise<void> {
  try {
    load(await iotApi.resetSettings())
    toast.info('Đã khôi phục giá trị mặc định của báo cáo (giữ hiệu chỉnh và người nhận khẩn cấp).')
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
// Bỏ thay đổi chưa lưu.
function discard(): void {
  form.value = JSON.parse(saved.value) as MonitorSettingsInput
}

// Yêu cầu hiệu chỉnh và chờ kết quả.
async function calibrate(): Promise<void> {
  error.value = ''
  try {
    toast.info(await iotApi.calibrate())
    calibrating.value = true
    const before = full.value?.calibrated_at ?? null
    const started = Date.now()
    // Kiểm tra định kỳ đã hiệu chỉnh xong chưa.
    const poll = async (): Promise<void> => {
      const s = await iotApi.settings()
      if (s.calibrated_at !== before || (!s.calibration_pending && Date.now() - started > 3000)) {
        calibrating.value = false
        const keep = form.value
        full.value = s
        if (keep) form.value = keep
        toast[s.calibrated_at !== before ? 'success' : 'error'](
          s.calibrated_at !== before ? 'Đã hiệu chỉnh tư thế chuẩn.' : 'Hiệu chỉnh thất bại: camera chưa thấy rõ mũi và hai vai.',
        )
        return
      }
      if (Date.now() - started < 20_000) pollTimer = window.setTimeout(poll, 1000)
      else calibrating.value = false
    }
    pollTimer = window.setTimeout(poll, 1500)
  } catch (err) {
    error.value = getErrorMessage(err)
  }
}

// Gửi thử tin SOS.
async function sosTest(): Promise<void> {
  if (dirty.value) await save()
  try {
    toast.success(await iotApi.sosTest())
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Thiết bị" title="Cài đặt giám sát" description="Ngưỡng cảnh báo cho thiết bị của bạn. Mặc định theo bảng ngưỡng trong báo cáo; thiết bị áp dụng gần như ngay lập tức.">
      <template #actions>
        <button class="btn-ghost" @click="reset"><AppIcon name="refresh" :size="16" /> Mặc định</button>
        <button class="btn-secondary" :disabled="!dirty" @click="discard">Hủy</button>
        <button class="btn-primary" :disabled="!dirty || saving" @click="save">
          <AppIcon v-if="saving" name="spinner" :size="16" /> Lưu thay đổi
        </button>
      </template>
    </PageHeader>

    <FormAlert v-if="error">{{ error }}</FormAlert>
    <SkeletonBlock v-if="!form || !full" height="16rem" />
    <template v-else>
      <section class="bento grid-cols-1 xl:grid-cols-2">
        <BentoCell eyebrow="Bước đầu tiên" title="Hiệu chỉnh tư thế chuẩn">
          <p class="text-sm leading-relaxed text-muted">
            Ngồi thẳng lưng, nhìn màn hình như bình thường rồi bấm nút. Thiết bị ghi lại vị trí mũi và góc cổ trong 5 giây làm mốc của riêng bạn.
          </p>
          <dl class="mt-6 grid grid-cols-2 gap-y-2.5 text-[13px]">
            <dt class="text-muted">Lần hiệu chỉnh</dt>
            <dd class="text-right text-ink">{{ full.calibrated_at ? fmtDateTime(full.calibrated_at) : 'Chưa hiệu chỉnh' }}</dd>
            <dt class="text-muted">Mũi so với vai (chuẩn)</dt>
            <dd class="num text-right text-ink">{{ full.baseline_nose_rel?.toFixed(3) ?? '—' }}</dd>
            <dt class="text-muted">Góc cổ (chuẩn)</dt>
            <dd class="num text-right text-ink">{{ full.baseline_neck_deg !== null ? `${full.baseline_neck_deg.toFixed(1)}°` : 'Không thấy tai' }}</dd>
          </dl>
          <button class="btn-primary mt-6" :disabled="calibrating" @click="calibrate">
            <AppIcon :name="calibrating ? 'spinner' : 'target'" :size="16" /> {{ calibrating ? 'Đang hiệu chỉnh… ngồi thẳng' : 'Hiệu chỉnh ngay' }}
          </button>
        </BentoCell>

        <BentoCell eyebrow="Thiết bị" title="Còi & chế độ demo">
          <div class="space-y-6">
            <div class="flex items-center justify-between gap-6">
              <div>
                <p class="text-sm font-medium text-ink">Còi nhắc nhở</p>
                <p class="text-xs text-muted">Tắt khi cần yên tĩnh (lớp học). LED vẫn hoạt động.</p>
              </div>
              <ToggleSwitch v-model="form.buzzer_enabled" label="Bật còi" />
            </div>
            <div class="flex items-center justify-between gap-6 border-t border-line pt-6">
              <div>
                <p class="text-sm font-medium text-ink">Chế độ demo</p>
                <p class="text-xs text-muted">Chỉ tua nhanh thời gian ngồi ×90 (45 phút ≈ 30 giây). Phím tắt: Ctrl + Shift + D.</p>
              </div>
              <ToggleSwitch v-model="form.demo_mode" label="Bật chế độ demo" />
            </div>
          </div>
        </BentoCell>
      </section>

      <section class="bento grid-cols-1 xl:grid-cols-3">
        <BentoCell v-for="g in GROUPS" :key="g.title" :eyebrow="g.eyebrow" :title="g.title">
          <div class="space-y-6">
            <div v-for="f in g.fields" :key="f.key">
              <label :for="f.key" class="text-sm font-medium text-ink">{{ f.label }}</label>
              <div class="mt-2 flex items-center gap-3">
                <input :id="f.key" v-model.number="form[f.key]" type="range" :min="f.min" :max="f.max" :step="f.step" class="flex-1 accent-[#111827]" />
                <div class="relative w-28">
                  <input v-model.number="form[f.key]" type="number" :min="f.min" :max="f.max" :step="f.step" class="input num h-9 pr-12 text-right text-sm" :aria-label="f.label" @blur="clampField(f)" />
                  <span class="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-xs text-muted">{{ f.unit }}</span>
                </div>
              </div>
              <p class="mt-1.5 text-xs text-muted">{{ f.help }}</p>
            </div>
          </div>
        </BentoCell>
      </section>

      <BentoCell eyebrow="Khẩn cấp (SOS)" title="Người nhận khi nghi gục xuống bàn">
        <div class="max-w-md">
          <div>
            <label for="sos-email" class="text-sm font-medium text-ink">Email</label>
            <input id="sos-email" v-model="form.sos_email" type="email" class="input mt-2" placeholder="nguoithan@example.com" />
            <p class="mt-1.5 text-xs text-muted">
              Gửi email khi gục quá thời gian đặt ở trên.
              <span v-if="!full.email_enabled" class="text-alert">Máy chủ chưa cấu hình SMTP: email chỉ ghi vào log.</span>
            </p>
          </div>
        </div>
        <button class="btn-secondary mt-6" @click="sosTest"><AppIcon name="bell" :size="16" /> Gửi thử thông báo khẩn cấp</button>
      </BentoCell>
    </template>
  </div>
</template>
