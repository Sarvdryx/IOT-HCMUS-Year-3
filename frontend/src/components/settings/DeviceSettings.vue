<!-- Tab Thiết bị trong Cài đặt: danh sách thiết bị, hướng dẫn gắn thiết bị, Wi-Fi và MQTT. -->
<script setup lang="ts">
import { iotApi } from '@/api/iot'
import WifiSetup from '@/components/iot/WifiSetup.vue'
import DeviceCard from '@/components/settings/device/DeviceCard.vue'
import MqttCard from '@/components/settings/device/MqttCard.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import { useAsync } from '@/composables/useAsync'

const { data, run } = useAsync(iotApi.myDevices)

const STEPS = [
  'Bật thiết bị (ESP32-CAM hoặc webcam qua camera bridge) và edge AI worker trên máy chủ',
  'Thiết bị tự xuất hiện ở trang này với nhãn Chưa có chủ ngay khi worker gửi dữ liệu',
  'Bấm Gắn vào tài khoản của tôi, từ lúc đó dữ liệu, cảnh báo và cài đặt thuộc về tài khoản này',
  'Sang tab Cảnh báo, bấm Hiệu chỉnh ngay và ngồi thẳng 5 giây',
]
</script>

<template>
  <div class="space-y-4">
    <SkeletonBlock v-if="!data" height="12rem" />
    <InsightCard v-else-if="data.length === 0" title="Gắn thiết bị vào tài khoản">
      <ol class="max-w-2xl space-y-4">
        <li v-for="(s, i) in STEPS" :key="i" class="flex gap-4 text-sm leading-relaxed">
          <span class="num grid size-6 shrink-0 place-items-center rounded-md border border-line text-xs font-semibold">{{ i + 1 }}</span>
          <span class="text-muted">{{ s }}</span>
        </li>
      </ol>
    </InsightCard>
    <DeviceCard v-for="d in data ?? []" :key="d.id" :device="d" @changed="run" />

    <div class="grid gap-4 xl:grid-cols-3">
      <WifiSetup />
      <MqttCard />
    </div>
  </div>
</template>
