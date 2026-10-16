<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useToastStore } from '@/stores/toast'
import type { AlertThresholds } from '@/types/iot'

const toast = useToastStore()
const form = ref<AlertThresholds | null>(null)
const saved = ref<string>('')
const saving = ref(false)

onMounted(async () => {
  form.value = await iotApi.getThresholds()
  saved.value = JSON.stringify(form.value)
})
const dirty = computed(() => !!form.value && JSON.stringify(form.value) !== saved.value)

type NumKey = Exclude<keyof AlertThresholds, 'buzzer_enabled' | 'quiet_hours'>
interface FieldDef {
  key: NumKey
  label: string
  unit: string
  min: number
  max: number
  step: number
  help: string
  source: string
}
const GROUPS: { title: string; eyebrow: string; fields: FieldDef[] }[] = [
  {
    eyebrow: 'Camera · AI',
    title: 'Tư thế',
    fields: [
      { key: 'neck_angle_max_deg', label: 'Góc cổ tối đa', unit: '°', min: 5, max: 45, step: 1, help: 'Vượt ngưỡng = cúi đầu', source: 'ESP32-CAM' },
      { key: 'shoulder_tilt_max_deg', label: 'Độ lệch vai tối đa', unit: '°', min: 2, max: 20, step: 1, help: 'Vai cao vai thấp', source: 'ESP32-CAM' },
      { key: 'bad_posture_grace_seconds', label: 'Thời gian chờ trước khi báo', unit: 'giây', min: 5, max: 300, step: 5, help: 'Tránh báo khi chỉ cúi thoáng qua', source: 'Server' },
    ],
  },
  {
    eyebrow: 'Cảm biến',
    title: 'Khoảng cách & môi trường',
    fields: [
      { key: 'distance_min_cm', label: 'Khoảng cách tối thiểu', unit: 'cm', min: 20, max: 100, step: 1, help: 'Gần hơn = LED vàng', source: 'Siêu âm' },
      { key: 'brightness_min', label: 'Độ sáng tối thiểu', unit: '/255', min: 0, max: 255, step: 5, help: 'Tối hơn = LED vàng', source: 'ESP32-CAM' },
    ],
  },
  {
    eyebrow: 'Nhắc nhở',
    title: 'Thời gian ngồi & còi',
    fields: [
      { key: 'sitting_max_minutes', label: 'Ngồi liên tục tối đa', unit: 'phút', min: 15, max: 180, step: 5, help: 'Sau đó nhắc đứng dậy', source: 'Server' },
      { key: 'buzzer_repeat_seconds', label: 'Lặp lại còi sau', unit: 'giây', min: 30, max: 900, step: 10, help: 'Nếu vẫn sai tư thế', source: 'Buzzer' },
    ],
  },
]

function clampField(f: FieldDef): void {
  if (!form.value) return
  const v = Number(form.value[f.key])
  form.value[f.key] = Number.isFinite(v) ? Math.min(f.max, Math.max(f.min, v)) : f.min
}

async function save(): Promise<void> {
  if (!form.value) return
  saving.value = true
  form.value = await iotApi.saveThresholds(form.value)
  saved.value = JSON.stringify(form.value)
  saving.value = false
  toast.success('Đã lưu ngưỡng cảnh báo (mô phỏng).')
}
async function reset(): Promise<void> {
  form.value = await iotApi.resetThresholds()
  saved.value = JSON.stringify(form.value)
  toast.info('Đã khôi phục giá trị mặc định.')
}
function discard(): void {
  form.value = JSON.parse(saved.value) as AlertThresholds
}
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Quản trị" title="Ngưỡng cảnh báo" description="Giá trị mặc định cho mọi thiết bị. Thiết bị nhận cấu hình mới ở lần đồng bộ kế tiếp.">
      <template #actions>
        <button class="btn-ghost" @click="reset"><AppIcon name="refresh" :size="16" /> Mặc định</button>
        <button class="btn-secondary" :disabled="!dirty" @click="discard">Hủy</button>
        <button class="btn-primary" :disabled="!dirty || saving" @click="save">
          <AppIcon v-if="saving" name="spinner" :size="16" /> Lưu thay đổi
        </button>
      </template>
    </PageHeader>

    <SkeletonBlock v-if="!form" height="16rem" />
    <template v-else>
      <section class="bento grid-cols-1 xl:grid-cols-3">
        <BentoCell v-for="g in GROUPS" :key="g.title" :eyebrow="g.eyebrow" :title="g.title">
          <div class="space-y-6">
            <div v-for="f in g.fields" :key="f.key">
              <div class="flex items-baseline justify-between gap-3">
                <label :for="f.key" class="text-sm font-medium text-ink">{{ f.label }}</label>
                <span class="text-[11px] tracking-[0.08em] text-muted uppercase">{{ f.source }}</span>
              </div>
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

      <section class="bento grid-cols-1 xl:grid-cols-2">
        <BentoCell eyebrow="Buzzer" title="Còi chíp">
          <div class="flex items-center justify-between gap-6">
            <p class="text-sm text-muted">Cho phép thiết bị kêu còi khi LED chuyển đỏ.</p>
            <ToggleSwitch v-model="form.buzzer_enabled" label="Bật còi chíp" />
          </div>
        </BentoCell>
        <BentoCell eyebrow="Lịch" title="Giờ yên lặng">
          <div class="flex flex-wrap items-center justify-between gap-6">
            <p class="text-sm text-muted">Tắt còi trong khung giờ này.</p>
            <ToggleSwitch
              :model-value="form.quiet_hours !== null"
              label="Bật giờ yên lặng"
              @update:model-value="(v: boolean) => form && (form.quiet_hours = v ? { start: '22:00', end: '07:00' } : null)"
            />
          </div>
          <div v-if="form.quiet_hours" class="mt-5 flex items-center gap-3">
            <input v-model="form.quiet_hours.start" type="time" class="input num h-9 w-32 text-sm" aria-label="Bắt đầu" />
            <span class="text-muted">→</span>
            <input v-model="form.quiet_hours.end" type="time" class="input num h-9 w-32 text-sm" aria-label="Kết thúc" />
          </div>
        </BentoCell>
      </section>

      <p class="text-xs text-muted">Lưu tạm trong bộ nhớ trình duyệt (mô phỏng) — sẽ nối với bảng <code>alert_thresholds</code>.</p>
    </template>
  </div>
</template>
