<!-- Card hai lớp kiểu dashboard: khung xám nhạt chứa tiêu đề nhỏ, ruột trắng chứa nội dung. -->
<script setup lang="ts">
withDefaults(defineProps<{ title: string; meta?: string; flush?: boolean }>(), { meta: undefined, flush: false })
</script>

<template>
  <section class="flex min-w-0 flex-col rounded-md border border-line bg-subtle">
    <header class="flex min-h-11 items-center justify-between gap-3 px-4 py-2">
      <h2 class="flex min-w-0 items-baseline gap-2 truncate text-[13px] font-medium text-ink">
        {{ title }}
        <span v-if="meta" class="num truncate font-normal text-muted">{{ meta }}</span>
      </h2>
      <div v-if="$slots.actions" class="flex shrink-0 items-center gap-2"><slot name="actions" /></div>
    </header>
    <div class="m-1 mt-0 flex min-h-0 flex-1 flex-col overflow-hidden rounded-md border border-line bg-surface" :class="flush ? '' : 'p-8'">
      <slot />
    </div>
  </section>
</template>
