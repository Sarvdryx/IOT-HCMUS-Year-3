<!-- Card Thói quen ngồi trên trang Lịch sử: các nhận xét rút ra từ dữ liệu tư thế và cảnh báo trong kỳ. -->
<script setup lang="ts">
import { ref, watch } from 'vue'
import { iotApi, type HistoryRange } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import type { AnalyticsData } from '@/types/iot'

const props = defineProps<{ range: HistoryRange }>()

const data = ref<AnalyticsData | null>(null)
const failed = ref(false)
// Tải số liệu phân tích.
async function load(): Promise<void> {
  data.value = null
  failed.value = false
  try {
    data.value = await iotApi.analytics(props.range)
  } catch {
    failed.value = true
  }
}
watch(() => props.range, load, { immediate: true })

const PERIOD = { week: '7 ngày', month: '30 ngày', quarter: '90 ngày' } as const

const TONE = {
  good: { icon: 'checkCircle', cls: 'text-safe' },
  bad: { icon: 'alert', cls: 'text-alert' },
  neutral: { icon: 'info', cls: 'text-muted' },
} as const
</script>

<template>
  <InsightCard title="Thói quen ngồi" :meta="PERIOD[range]">
    <p v-if="failed" class="text-sm text-alert">Không tải được số liệu phân tích. Thử tải lại trang</p>
    <SkeletonBlock v-else-if="!data" height="120px" />
    <p v-else-if="!data.insights.length" class="text-sm text-muted">Chưa đủ dữ liệu để rút ra nhận xét</p>
    <ul v-else class="space-y-3">
      <li v-for="(i, k) in data.insights" :key="k" class="flex gap-3 text-sm leading-relaxed text-ink">
        <AppIcon :name="TONE[i.tone].icon" :size="18" class="mt-0.5 shrink-0" :class="TONE[i.tone].cls" />
        <span>{{ i.text }}</span>
      </li>
    </ul>
  </InsightCard>
</template>
