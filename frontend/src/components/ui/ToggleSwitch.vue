<!-- Công tắc bật tắt. -->
<script setup lang="ts">
const model = defineModel<boolean>({ required: true })
withDefaults(defineProps<{ label: string; disabled?: boolean }>(), { disabled: false })
</script>

<template>
  <button
    type="button"
    role="switch"
    :aria-checked="model"
    :aria-label="label"
    :disabled="disabled"
    class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-md border transition-colors disabled:cursor-not-allowed disabled:opacity-50"
    :class="model ? 'border-ink bg-ink' : 'border-line bg-subtle'"
    @click="model = !model"
  >
    <span class="inline-block size-4 rounded-md bg-surface transition-transform" :class="model ? 'translate-x-6' : 'translate-x-1'" />
  </button>
</template>
