<!-- Vùng hiển thị thông báo nổi. -->
<script setup lang="ts">
import { useToastStore } from '@/stores/toast'
import AppIcon from './AppIcon.vue'

const toast = useToastStore()
const icon = { success: 'checkCircle', error: 'alert', info: 'info' } as const
</script>

<template>
  <div class="pointer-events-none fixed right-4 bottom-4 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2" aria-live="polite">
    <TransitionGroup
      enter-from-class="translate-y-2 opacity-0"
      enter-active-class="transition duration-200"
      leave-active-class="transition duration-150"
      leave-to-class="opacity-0"
    >
      <div
        v-for="t in toast.items"
        :key="t.id"
        role="status"
        class="pointer-events-auto flex items-start gap-3 rounded-md border bg-surface px-4 py-3.5 text-sm text-ink"
        :class="t.kind === 'error' ? 'border-alert' : t.kind === 'success' ? 'border-safe' : 'border-ink'"
      >
        <AppIcon
          :name="icon[t.kind]"
          :size="18"
          class="mt-px shrink-0"
          :class="t.kind === 'error' ? 'text-alert' : t.kind === 'success' ? 'text-safe' : 'text-ink'"
        />
        <span class="flex-1 leading-snug">{{ t.text }}</span>
        <button class="text-muted hover:text-ink" aria-label="Đóng" @click="toast.dismiss(t.id)">
          <AppIcon name="x" :size="16" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
