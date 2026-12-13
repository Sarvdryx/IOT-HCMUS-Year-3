<!-- Card hành vi thiết bị: bật tắt còi và chế độ demo. -->
<script setup lang="ts">
import { computed } from 'vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SettingRow from '@/components/ui/SettingRow.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'
import { demoSummary } from '@/utils/demo'

const store = useMonitorSettingsStore()
const demoHelp = computed(() => `${store.full ? demoSummary(store.full) : 'Tua nhanh thời gian ngồi'}. Phím tắt Ctrl Shift D`)
</script>

<template>
  <InsightCard v-if="store.form" title="Còi và chế độ demo">
    <div class="divide-y divide-line">
      <SettingRow label="Còi nhắc nhở" help="Tắt khi cần yên tĩnh, ví dụ trong lớp học. LED vẫn hoạt động">
        <ToggleSwitch v-model="store.form.buzzer_enabled" label="Bật còi" />
      </SettingRow>
      <SettingRow label="Chế độ demo" :help="demoHelp">
        <ToggleSwitch v-model="store.form.demo_mode" label="Bật chế độ demo" />
      </SettingRow>
    </div>
  </InsightCard>
</template>
