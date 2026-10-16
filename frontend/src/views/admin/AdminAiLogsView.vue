<script setup lang="ts">
import { computed, ref } from 'vue'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatTile from '@/components/ui/StatTile.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useAsync } from '@/composables/useAsync'
import type { PostureStatus } from '@/types/iot'

const { data, loading, run } = useAsync(iotApi.aiLogs)
const filter = ref<'all' | PostureStatus | 'low'>('all')
const list = computed(() =>
  (data.value ?? []).filter((l) => (filter.value === 'all' ? true : filter.value === 'low' ? l.confidence < 0.7 : l.result === filter.value)),
)
const avgLatency = computed(() => (data.value?.length ? Math.round(data.value.reduce((s, l) => s + l.latency_ms, 0) / data.value.length) : null))
const p95 = computed(() => {
  if (!data.value?.length) return null
  const s = [...data.value].map((l) => l.latency_ms).sort((a, b) => a - b)
  return s[Math.floor(s.length * 0.95)] ?? null
})
const lowConf = computed(() => data.value?.filter((l) => l.confidence < 0.7).length ?? null)
const time = (iso: string) => new Date(iso).toLocaleTimeString('vi-VN')
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Quản trị" title="Nhật ký AI" description="Kết quả suy luận tư thế theo từng khung hình: mô hình, độ trễ, độ tin cậy.">
      <template #actions><button class="btn-secondary" :disabled="loading" @click="run"><AppIcon name="refresh" :size="16" /> Làm mới</button></template>
    </PageHeader>

    <section class="bento grid-cols-1 sm:grid-cols-3">
      <StatTile label="Độ trễ trung bình" :value="avgLatency" unit="ms" />
      <StatTile label="Độ trễ p95" :value="p95" unit="ms" :tone="p95 !== null && p95 > 120 ? 'alert' : 'neutral'" />
      <StatTile label="Độ tin cậy < 70%" :value="lowConf" caption="Thường do thiếu sáng hoặc camera lệch" />
    </section>

    <SegmentedControl
      v-model="filter"
      label="Lọc nhật ký"
      :options="[
        { value: 'all', label: 'Tất cả' },
        { value: 'good', label: 'Đúng' },
        { value: 'bad', label: 'Sai' },
        { value: 'away', label: 'Vắng' },
        { value: 'low', label: 'Tin cậy thấp' },
      ]"
    />

    <div class="overflow-hidden rounded-md border border-line bg-surface">
      <div v-if="loading && !data" class="p-8"><SkeletonBlock :lines="6" /></div>
      <div v-else class="max-h-[36rem] overflow-auto">
        <table class="table min-w-[760px]">
          <thead class="sticky top-0 bg-surface">
            <tr><th>Thời điểm</th><th>Mã suy luận</th><th>Thiết bị</th><th>Mô hình</th><th>Kết quả</th><th class="text-right">Tin cậy</th><th class="text-right">Độ trễ</th></tr>
          </thead>
          <tbody>
            <tr v-for="l in list" :key="l.id" class="num">
              <td>{{ time(l.ts) }}</td>
              <td class="text-muted">{{ l.id }}</td>
              <td>{{ l.device_id }}</td>
              <td class="text-muted">{{ l.model }}</td>
              <td><StatusBadge :kind="l.result" /></td>
              <td class="text-right" :class="l.confidence < 0.7 ? 'font-medium text-alert' : ''">{{ Math.round(l.confidence * 100) }}%</td>
              <td class="text-right" :class="l.latency_ms > 120 ? 'font-medium text-alert' : ''">{{ l.latency_ms }} ms</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <p class="text-xs text-muted">Dữ liệu mô phỏng — sẽ nối với bảng <code>ai_inference_logs</code>.</p>
  </div>
</template>
