<!-- Logo của app. -->
<script setup lang="ts">
withDefaults(defineProps<{ compact?: boolean; inverted?: boolean }>(), { compact: false, inverted: false })
</script>

<template>
  <div class="flex items-center gap-3">
    <svg viewBox="0 0 32 32" class="size-8 shrink-0" aria-hidden="true">
      <rect width="32" height="32" rx="8" :fill="inverted ? '#FFFFFF' : '#111827'" />
      <path d="M16 10v13M11 15h10" stroke="#0EA5E9" stroke-width="1.75" stroke-linecap="round" />
      <circle cx="16" cy="7.5" r="2.5" :fill="inverted ? '#111827' : '#FFFFFF'" />
      <circle cx="16" cy="24" r="1.75" fill="#059669" />
    </svg>
    <div v-if="!compact" class="leading-none">
      <p class="text-[15px] font-semibold tracking-tight" :class="inverted ? 'text-white' : 'text-ink'">PostureAI</p>
      <p class="mt-1 text-[11px] font-medium tracking-[0.08em] uppercase" :class="inverted ? 'text-white/60' : 'text-muted'">
        Posture Monitoring
      </p>
    </div>
  </div>
</template>
