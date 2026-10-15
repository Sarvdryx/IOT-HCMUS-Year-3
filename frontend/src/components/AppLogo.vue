<script setup lang="ts">
withDefaults(defineProps<{ light?: boolean }>(), { light: false })
</script>

<template>
  <div class="flex items-center gap-2.5">
    <div class="grid size-10 place-items-center rounded-xl bg-gradient-to-br from-teal-400 to-emerald-600 shadow-lg shadow-teal-900/20">
      <svg viewBox="0 0 24 24" class="size-6" fill="none" stroke="white" stroke-width="2" stroke-linecap="round">
        <circle cx="12" cy="4.5" r="2" fill="white" stroke="none" />
        <path d="M12 8c-1.6 2.2 1.6 3.8 0 6s1.6 3.8 0 6" />
      </svg>
    </div>
    <div class="leading-tight">
      <p class="text-lg font-extrabold tracking-tight" :class="light ? 'text-white' : 'text-slate-900'">
        Posture<span class="text-teal-500">AI</span>
      </p>
      <p class="text-[11px] font-medium" :class="light ? 'text-teal-100/70' : 'text-slate-500'">Smart Health Monitoring</p>
    </div>
  </div>
</template>
