<!-- Tab Cảnh báo trong Cài đặt: hiệu chỉnh, ngưỡng, còi và demo, báo khẩn cấp, thanh lưu. -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import CalibrationCard from '@/components/settings/monitor/CalibrationCard.vue'
import DeviceBehaviorCard from '@/components/settings/monitor/DeviceBehaviorCard.vue'
import SaveBar from '@/components/settings/monitor/SaveBar.vue'
import SosCard from '@/components/settings/monitor/SosCard.vue'
import ThresholdCard from '@/components/settings/monitor/ThresholdCard.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'

const store = useMonitorSettingsStore()
onMounted(() => void store.load())
onBeforeUnmount(() => {
  store.stopPolling()
  store.discard()
})
</script>

<template>
  <div class="space-y-4">
    <FormAlert v-if="store.error">{{ store.error }}</FormAlert>
    <SkeletonBlock v-if="!store.form" height="16rem" />
    <template v-else>
      <CalibrationCard />
      <ThresholdCard />
      <div class="grid gap-4 xl:grid-cols-2">
        <DeviceBehaviorCard />
        <SosCard />
      </div>
      <SaveBar />
    </template>
  </div>
</template>
