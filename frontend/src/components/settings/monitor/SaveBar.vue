<!-- Thanh lưu dính ở đáy màn hình, chỉ hiện khi có thay đổi chưa lưu. -->
<script setup lang="ts">
import AppIcon from '@/components/ui/AppIcon.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'

const store = useMonitorSettingsStore()
</script>

<template>
  <div v-if="store.dirty" class="sticky bottom-4 z-20 flex flex-wrap items-center justify-between gap-4 rounded-md border border-ink bg-surface px-5 py-3">
    <p class="text-sm text-ink">Có thay đổi chưa lưu</p>
    <div class="flex gap-2">
      <button class="btn-secondary h-9" @click="store.discard()">Hủy</button>
      <button class="btn-primary h-9" :disabled="store.saving" @click="store.save()">
        <AppIcon v-if="store.saving" name="spinner" :size="16" /> Lưu thay đổi
      </button>
    </div>
  </div>
</template>
