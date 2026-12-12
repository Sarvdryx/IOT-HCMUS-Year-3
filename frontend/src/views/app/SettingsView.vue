<!-- Trang Cài đặt: ba tab Thiết bị, Cảnh báo, Tài khoản. Tab đang mở lưu trong ?tab= để link thẳng được. -->
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AccountSettings from '@/components/settings/AccountSettings.vue'
import DeviceSettings from '@/components/settings/DeviceSettings.vue'
import MonitorSettings from '@/components/settings/MonitorSettings.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SegmentedControl from '@/components/ui/SegmentedControl.vue'

type Tab = 'device' | 'monitoring' | 'account'
const TABS: { value: Tab; label: string }[] = [
  { value: 'device', label: 'Thiết bị' },
  { value: 'monitoring', label: 'Cảnh báo' },
  { value: 'account', label: 'Tài khoản' },
]

const route = useRoute()
const router = useRouter()
const tab = computed<Tab>({
  get: () => TABS.find((t) => t.value === route.query.tab)?.value ?? 'device',
  set: (v) => void router.replace({ query: { ...route.query, tab: v } }),
})
</script>

<template>
  <div class="space-y-10">
    <PageHeader title="Cài đặt">
      <template #actions>
        <SegmentedControl v-model="tab" label="Mục cài đặt" :options="TABS" />
      </template>
    </PageHeader>

    <DeviceSettings v-if="tab === 'device'" />
    <MonitorSettings v-else-if="tab === 'monitoring'" />
    <AccountSettings v-else />
  </div>
</template>
