<!-- Card MQTT: trạng thái broker và các topic để theo dõi thiết bị trên điện thoại. -->
<script setup lang="ts">
import { onMounted } from 'vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import { MQTT_TOPICS } from '@/constants/settings'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import { useToastStore } from '@/stores/toast'

const store = useMonitorSettingsStore()
const toast = useToastStore()
onMounted(() => {
  if (!store.full) void store.load()
})

// Chép tên topic vào clipboard.
async function copy(text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text)
    toast.success('Đã chép')
  } catch {
    toast.error('Không chép được, hãy bôi đen rồi chép tay')
  }
}
</script>

<template>
  <InsightCard title="MQTT" :meta="store.full?.mqtt_enabled ? (store.full.mqtt_connected ? 'Đã kết nối' : 'Chưa kết nối') : undefined">
    <SkeletonBlock v-if="!store.full" height="10rem" />
    <template v-else-if="store.full.mqtt_enabled">
      <p class="text-[13px] text-muted">Broker <span class="num text-ink">{{ store.full.mqtt_broker }}</span></p>
      <ul class="mt-4 divide-y divide-line border-y border-line">
        <li v-for="t in MQTT_TOPICS" :key="t.sub" class="flex items-center justify-between gap-4 py-2.5">
          <div class="min-w-0">
            <p class="num truncate text-[13px] text-ink">{{ store.full.mqtt_topic }}/{{ t.sub }}</p>
            <p class="text-xs text-muted">{{ t.help }}</p>
          </div>
          <button type="button" class="btn-ghost shrink-0 text-xs" @click="copy(`${store.full.mqtt_topic}/${t.sub}`)">Chép</button>
        </li>
      </ul>
      <p class="mt-4 text-xs leading-relaxed text-muted">
        Dùng app IoT MQTT Panel trên Android hoặc MQTTool trên iOS, thêm broker ở trên rồi subscribe các topic.
        Topic <span class="num">{{ store.full.mqtt_topic }}/#</span> nhận tất cả
      </p>
    </template>
    <p v-else class="text-sm leading-relaxed text-muted">
      Máy chủ chưa cấu hình MQTT broker. Đặt <span class="num text-ink">MQTT_HOST</span> trong <span class="num text-ink">backend/.env</span> rồi khởi động lại backend
    </p>
  </InsightCard>
</template>
