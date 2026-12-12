<!-- Card hành vi thiết bị: bật tắt còi và chế độ demo. -->
<script setup lang="ts">
import InsightCard from '@/components/ui/InsightCard.vue'
import SettingRow from '@/components/ui/SettingRow.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'

const store = useMonitorSettingsStore()
</script>

<template>
  <InsightCard v-if="store.form" title="Còi và chế độ demo">
    <div class="divide-y divide-line">
      <SettingRow label="Còi nhắc nhở" help="Tắt khi cần yên tĩnh, ví dụ trong lớp học. LED vẫn hoạt động">
        <ToggleSwitch v-model="store.form.buzzer_enabled" label="Bật còi" />
      </SettingRow>
      <SettingRow label="Chế độ demo" help="Tua nhanh thời gian ngồi 90 lần, 45 phút còn khoảng 30 giây. Phím tắt Ctrl Shift D">
        <ToggleSwitch v-model="store.form.demo_mode" label="Bật chế độ demo" />
      </SettingRow>
    </div>
  </InsightCard>
</template>
