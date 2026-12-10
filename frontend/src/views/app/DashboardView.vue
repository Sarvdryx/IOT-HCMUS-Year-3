<script setup lang="ts">
import { computed } from 'vue'
import { iotApi } from '@/api/iot'
import ColumnChart from '@/components/charts/ColumnChart.vue'
import LineChart from '@/components/charts/LineChart.vue'
import TimelineStrip from '@/components/charts/TimelineStrip.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatTile from '@/components/ui/StatTile.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { ALERT_LABEL } from '@/constants/iot'
import { useAuthStore } from '@/stores/auth'
import { fmtMinutes, fmtWeekday, timeAgo } from '@/utils/format'

const auth = useAuthStore()
const { data, loading, error, run } = useAsync(iotApi.dashboard)
const settingsQ = useAsync(iotApi.settings)
const S = computed(() => settingsQ.data.value)

const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 11 ? 'Chào buổi sáng' : h < 18 ? 'Chào buổi chiều' : 'Chào buổi tối'
})
const today = computed(() => new Date().toLocaleDateString('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' }))

const t = computed(() => data.value?.today ?? null)
const goodRatio = computed(() => (t.value && t.value.good_minutes + t.value.bad_minutes > 0 ? Math.round((t.value.good_minutes / (t.value.good_minutes + t.value.bad_minutes)) * 100) : null))
const scoreDelta = computed(() => {
  const w = data.value?.week
  if (!w || w.length < 2) return null
  return (w[w.length - 1]?.score ?? 0) - (w[w.length - 2]?.score ?? 0)
})

const weekLabels = computed(() => data.value?.week.map((d) => fmtWeekday(d.date)) ?? [])
const weekValues = computed(() => ({
  good: data.value?.week.map((d) => d.good_minutes) ?? [],
  bad: data.value?.week.map((d) => d.bad_minutes) ?? [],
}))
const neckPoints = computed(() => data.value?.hourly_neck_angle.map((p) => ({ label: `${p.hour}h`, value: p.value })) ?? [])
const worstHour = computed(() => {
  const pts = data.value?.hourly_neck_angle.filter((p) => p.value !== null) ?? []
  return pts.reduce<{ hour: number; value: number | null } | null>((a, b) => (!a || (b.value ?? 0) > (a.value ?? 0) ? b : a), null)
})
</script>

<template>
  <div class="space-y-10">
    <PageHeader :eyebrow="today" :title="`${greeting}, ${auth.displayName}`" description="Tóm tắt tư thế ngồi hôm nay từ thiết bị ESP32-CAM của bạn.">
      <template #actions>
        <RouterLink :to="{ name: 'history' }" class="btn-secondary">Xem báo cáo</RouterLink>
        <RouterLink :to="{ name: 'live' }" class="btn-primary"><AppIcon name="activity" :size="16" /> Giám sát trực tiếp</RouterLink>
      </template>
    </PageHeader>

    <FormAlert v-if="error">
      {{ error }} <button class="ml-2 font-medium underline underline-offset-4" @click="run">Thử lại</button>
    </FormAlert>

    <!-- Headline numbers -->
    <section class="bento grid-cols-1 sm:grid-cols-2 xl:grid-cols-4" aria-label="Chỉ số hôm nay">
      <StatTile
        label="Điểm tư thế"
        :value="t?.score ?? null"
        unit="/100"
        :tone="t ? (t.score >= 80 ? 'safe' : 'alert') : 'neutral'"
        :caption="scoreDelta === null ? undefined : `${scoreDelta >= 0 ? '+' : ''}${scoreDelta} điểm so với hôm qua`"
      />
      <StatTile label="Ngồi đúng" :value="t ? fmtMinutes(t.good_minutes) : null" tone="safe" :caption="goodRatio === null ? undefined : `${goodRatio}% thời gian ngồi`" />
      <StatTile label="Ngồi sai" :value="t ? fmtMinutes(t.bad_minutes) : null" tone="alert" :caption="t ? `Góc cổ TB ${t.avg_neck_angle_deg}°` : undefined" />
      <StatTile label="Cảnh báo" :value="t?.alerts ?? null" :caption="t ? `Vắng mặt ${fmtMinutes(t.away_minutes)}` : undefined" />
    </section>

    <!-- Timeline + device -->
    <section class="bento grid-cols-1 xl:grid-cols-4">
      <BentoCell eyebrow="Hôm nay" title="Dòng thời gian tư thế" class="xl:col-span-3">
        <SkeletonBlock v-if="loading && !data" height="2.5rem" />
        <TimelineStrip v-else-if="data" :segments="data.timeline" />
      </BentoCell>

      <BentoCell eyebrow="Thiết bị" :title="data?.device?.name ?? (data ? 'Chưa gắn thiết bị' : 'Đang tải…')">
        <template v-if="data?.device">
          <div class="flex flex-1 flex-col gap-5">
            <StatusBadge :kind="data.device.status" />
            <LedIndicator :color="data.device.led" />
            <dl class="grid grid-cols-2 gap-y-2 text-[13px]">
              <dt class="text-muted">Tín hiệu</dt>
              <dd class="num text-right text-ink">{{ data.device.rssi_dbm ?? '—' }} dBm</dd>
              <dt class="text-muted">Camera</dt>
              <dd class="num text-right text-ink">{{ data.device.camera.fps }} fps</dd>
              <dt class="text-muted">Cập nhật</dt>
              <dd class="text-right text-ink">{{ timeAgo(data.device.last_seen) }}</dd>
            </dl>
            <RouterLink :to="{ name: 'devices' }" class="mt-auto text-[13px] font-medium text-ink underline underline-offset-4">Quản lý thiết bị</RouterLink>
          </div>
        </template>
        <div v-else-if="data" class="flex flex-1 flex-col gap-4 text-[13px] text-muted">
          <p>Tài khoản chưa có thiết bị nên chưa có dữ liệu tư thế.</p>
          <RouterLink :to="{ name: 'devices' }" class="btn-secondary self-start">Gắn thiết bị</RouterLink>
        </div>
        <SkeletonBlock v-else :lines="4" />
      </BentoCell>
    </section>

    <!-- Charts -->
    <section class="bento grid-cols-1 xl:grid-cols-2">
      <BentoCell eyebrow="7 ngày qua" title="Thời gian ngồi đúng / sai (phút)">
        <SkeletonBlock v-if="!data" height="220px" />
        <ColumnChart
          v-else
          :labels="weekLabels"
          :series="[
            { key: 'good', label: 'Ngồi đúng', color: 'var(--color-safe)' },
            { key: 'bad', label: 'Ngồi sai', color: 'var(--color-alert)' },
          ]"
          :values="weekValues"
          unit="phút"
          highlight-last
          summary="Biểu đồ cột phút ngồi đúng và sai trong 7 ngày"
        />
      </BentoCell>

      <BentoCell eyebrow="Hôm nay theo giờ" title="Góc cổ trung bình (°)">
        <SkeletonBlock v-if="!data" height="220px" />
        <template v-else>
          <LineChart
            :points="neckPoints"
            unit="°"
            :threshold="S?.neck_max_deg ?? 30"
            summary="Biểu đồ đường góc cổ trung bình theo giờ"
          />
          <p v-if="worstHour" class="mt-4 text-[13px] text-muted">
            Cúi nhiều nhất lúc <span class="num font-medium text-ink">{{ worstHour.hour }}h</span> ({{ worstHour.value }}°). Chỉ tính lúc camera thấy tai; ngưỡng chưa hiệu chỉnh {{ S?.neck_max_deg ?? 30 }}°.
          </p>
        </template>
      </BentoCell>
    </section>

    <!-- Alerts + guidance -->
    <section class="bento grid-cols-1 xl:grid-cols-[2fr_1fr]">
      <BentoCell eyebrow="Gần đây" title="Cảnh báo mới nhất" flush>
        <template #actions><RouterLink :to="{ name: 'alerts' }" class="btn-ghost">Tất cả</RouterLink></template>
        <p v-if="data && data.recent_alerts.length === 0" class="border-t border-line px-8 py-6 text-[13px] text-muted">Chưa có cảnh báo nào.</p>
        <ul v-else-if="data" class="divide-y divide-line border-t border-line">
          <li v-for="a in data.recent_alerts" :key="a.id" class="flex items-center gap-4 px-8 py-4">
            <span class="size-2 shrink-0 rounded-md" :class="a.type === 'device_offline' || a.type === 'poor_environment' || a.type === 'drowsy' ? 'bg-ink' : 'bg-alert'" />
            <div class="min-w-0 flex-1">
              <p class="text-sm font-medium text-ink">{{ ALERT_LABEL[a.type] }}</p>
              <p class="truncate text-[13px] text-muted">{{ a.message }}</p>
            </div>
            <span class="shrink-0 text-xs text-muted">{{ timeAgo(a.ts) }}</span>
          </li>
        </ul>
        <div v-else class="px-8 pb-8"><SkeletonBlock :lines="4" /></div>
      </BentoCell>

      <BentoCell eyebrow="Cách hệ thống nhắc bạn" title="Quy tắc phản hồi">
        <ol class="space-y-5 text-[13px] leading-relaxed">
          <li class="flex gap-3">
            <LedIndicator color="green" :show-label="false" />
            <span><span class="font-medium text-ink">LED xanh</span> — ngồi đúng: mũi và cổ không tụt quá mức so với lúc bạn hiệu chỉnh.</span>
          </li>
          <li class="flex gap-3">
            <LedIndicator color="red" :show-label="false" />
            <span><span class="font-medium text-ink">LED đỏ</span> — ngồi sai quá {{ S?.bad_hold_s ?? 10 }} giây, ngồi gần hơn {{ S?.too_close_cm ?? 50 }} cm, hoặc ngồi liên tục quá {{ S?.sit_max_min ?? 45 }} phút. Đỏ quá {{ S?.buzzer_after_s ?? 15 }} giây thì còi bíp; gục quá {{ S?.slump_sos_s ?? 30 }} giây thì còi liên tục và báo khẩn cấp.</span>
          </li>
          <li class="flex gap-3">
            <LedIndicator color="yellow" :show-label="false" />
            <span><span class="font-medium text-ink">LED vàng</span> — môi trường kém: ảnh tối hơn {{ S?.dark_brightness ?? 40 }}/255 hoặc camera không nhìn rõ trong 10 giây.</span>
          </li>
        </ol>
      </BentoCell>
    </section>
  </div>
</template>
