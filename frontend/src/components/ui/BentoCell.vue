<script setup lang="ts">
/** One cell of a `.bento` grid. Padding 2rem, title row optional. */
withDefaults(defineProps<{ eyebrow?: string; title?: string; flush?: boolean }>(), {
  eyebrow: undefined,
  title: undefined,
  flush: false,
})
</script>

<template>
  <section class="flex min-w-0 flex-col" :class="flush ? '' : 'p-8'">
    <header v-if="eyebrow || title || $slots.actions" class="mb-6 flex items-start justify-between gap-4" :class="flush ? 'px-8 pt-8' : ''">
      <div class="min-w-0">
        <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
        <h2 v-if="title" class="mt-1.5 text-[15px] font-semibold text-ink">{{ title }}</h2>
      </div>
      <div v-if="$slots.actions" class="flex shrink-0 items-center gap-2"><slot name="actions" /></div>
    </header>
    <div class="flex min-h-0 flex-1 flex-col"><slot /></div>
  </section>
</template>
