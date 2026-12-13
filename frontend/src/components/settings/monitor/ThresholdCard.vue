<!-- Card ngưỡng cảnh báo: thanh trượt và ô số cho từng ngưỡng, giới hạn và mặc định lấy từ backend. -->
<script setup lang="ts">
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SettingRow from '@/components/ui/SettingRow.vue'
import { THRESHOLD_GROUPS, type ThresholdField } from '@/constants/settings'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import type { SettingLimit } from '@/types/iot'

const store = useMonitorSettingsStore()

// Giới hạn của một ngưỡng theo cài đặt từ backend.
function lim(f: ThresholdField): SettingLimit {
  return store.full?.limits[f.key] ?? { default: 0, min: 0, max: 0, step: 1 }
}

// Dòng giải thích kèm giá trị mặc định.
function helpText(f: ThresholdField): string {
  const sep = f.unit === '°' || f.unit.startsWith('/') ? '' : ' '
  const def = `mặc định ${lim(f).default}${sep}${f.unit}`
  return f.help ? `${f.help}, ${def}` : def.charAt(0).toUpperCase() + def.slice(1)
}

// Kéo giá trị nhập tay về trong khoảng cho phép.
function clamp(f: ThresholdField): void {
  if (!store.form) return
  const { min, max } = lim(f)
  const v = Number(store.form[f.key])
  store.form[f.key] = Number.isFinite(v) ? Math.min(max, Math.max(min, v)) : min
}
</script>

<template>
  <InsightCard v-if="store.form" title="Ngưỡng cảnh báo" flush>
    <template #actions>
      <button class="btn-ghost h-8 text-[13px]" @click="store.reset()"><AppIcon name="refresh" :size="14" /> Khôi phục mặc định</button>
    </template>
    <div class="grid divide-y divide-line xl:grid-cols-3 xl:divide-x xl:divide-y-0">
      <section v-for="g in THRESHOLD_GROUPS" :key="g.title" class="p-8">
        <h3 class="eyebrow mb-5">{{ g.title }}</h3>
        <div class="divide-y divide-line">
          <SettingRow v-for="f in g.fields" :key="f.key" :label="f.label" :help="helpText(f)" :for-id="f.key" stacked>
            <input :id="f.key" v-model.number="store.form[f.key]" type="range" :min="lim(f).min" :max="lim(f).max" :step="lim(f).step" class="min-w-0 flex-1 accent-[#111827]" />
            <div class="relative w-28 shrink-0">
              <input
                v-model.number="store.form[f.key]"
                type="number"
                :min="lim(f).min"
                :max="lim(f).max"
                :step="lim(f).step"
                class="input num h-9 pr-12 text-right text-sm"
                :aria-label="f.label"
                @blur="clamp(f)"
              />
              <span class="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-xs text-muted">{{ f.unit }}</span>
            </div>
          </SettingRow>
        </div>
      </section>
    </div>
  </InsightCard>
</template>
