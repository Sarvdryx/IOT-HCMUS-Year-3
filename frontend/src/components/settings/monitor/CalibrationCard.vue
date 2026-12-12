<!-- Card hiệu chỉnh tư thế chuẩn: mốc hiện tại và nút hiệu chỉnh. -->
<script setup lang="ts">
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import { fmtDateTime } from '@/utils/format'

const store = useMonitorSettingsStore()
</script>

<template>
  <InsightCard v-if="store.full" title="Hiệu chỉnh tư thế chuẩn" :meta="store.full.calibrated_at ? `Lần gần nhất ${fmtDateTime(store.full.calibrated_at)}` : 'Chưa hiệu chỉnh'">
    <div class="flex flex-wrap items-center justify-between gap-6">
      <p class="max-w-xl text-sm leading-relaxed text-muted">
        Ngồi thẳng lưng, nhìn màn hình như bình thường rồi bấm nút. Thiết bị ghi lại vị trí mũi và góc cổ trong 5 giây làm mốc riêng của bạn
      </p>
      <dl class="flex gap-8 text-[13px]">
        <div>
          <dt class="text-muted">Mũi so với vai</dt>
          <dd class="num mt-0.5 font-medium text-ink">{{ store.full.baseline_nose_rel?.toFixed(3) ?? 'Chưa có' }}</dd>
        </div>
        <div>
          <dt class="text-muted">Góc cổ</dt>
          <dd class="num mt-0.5 font-medium text-ink">{{ store.full.baseline_neck_deg !== null ? `${store.full.baseline_neck_deg.toFixed(1)}°` : 'Không thấy tai' }}</dd>
        </div>
      </dl>
      <button class="btn-primary" :disabled="store.calibrating" @click="store.calibrate()">
        <AppIcon :name="store.calibrating ? 'spinner' : 'target'" :size="16" />
        {{ store.calibrating ? 'Đang hiệu chỉnh, hãy ngồi thẳng' : 'Hiệu chỉnh ngay' }}
      </button>
    </div>
  </InsightCard>
</template>
