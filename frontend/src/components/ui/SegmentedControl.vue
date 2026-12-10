<!-- Nhóm nút chọn một trong nhiều lựa chọn. -->
<script setup lang="ts" generic="T extends string">
const model = defineModel<T>({ required: true })
defineProps<{ options: { value: T; label: string }[]; label: string }>()
</script>

<template>
  <div role="radiogroup" :aria-label="label" class="inline-flex rounded-md border border-line bg-surface p-0.5">
    <button
      v-for="o in options"
      :key="o.value"
      type="button"
      role="radio"
      :aria-checked="model === o.value"
      class="h-8 rounded-md px-3 text-[13px] font-medium transition-colors"
      :class="model === o.value ? 'bg-ink text-white' : 'text-muted hover:text-ink'"
      @click="model = o.value"
    >
      {{ o.label }}
    </button>
  </div>
</template>
