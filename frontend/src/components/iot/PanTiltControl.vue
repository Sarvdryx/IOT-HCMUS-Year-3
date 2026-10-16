<script setup lang="ts">
/** Two SG90 servos on the pan-tilt bracket. Range 0–180°, 90° = centred. */
import AppIcon from '@/components/ui/AppIcon.vue'

const pan = defineModel<number>('pan', { required: true })
const tilt = defineModel<number>('tilt', { required: true })
withDefaults(defineProps<{ disabled?: boolean }>(), { disabled: false })

const STEP = 5
const clamp = (v: number) => Math.min(180, Math.max(0, v))
function nudge(axis: 'pan' | 'tilt', d: number): void {
  if (axis === 'pan') pan.value = clamp(pan.value + d)
  else tilt.value = clamp(tilt.value + d)
}
function center(): void {
  pan.value = 90
  tilt.value = 90
}
</script>

<template>
  <div class="grid gap-8 sm:grid-cols-[auto_1fr] sm:items-center">
    <!-- D-pad -->
    <div class="grid w-fit grid-cols-3 gap-1" role="group" aria-label="Điều khiển góc camera">
      <span />
      <button class="btn-secondary h-11 w-11 px-0" :disabled="disabled" aria-label="Ngẩng lên" @click="nudge('tilt', -STEP)"><AppIcon name="chevronUp" /></button>
      <span />
      <button class="btn-secondary h-11 w-11 px-0" :disabled="disabled" aria-label="Quay trái" @click="nudge('pan', STEP)"><AppIcon name="chevronLeft" /></button>
      <button class="btn-primary h-11 w-11 px-0" :disabled="disabled" aria-label="Về giữa" title="Về giữa (90°/90°)" @click="center"><AppIcon name="target" :size="18" /></button>
      <button class="btn-secondary h-11 w-11 px-0" :disabled="disabled" aria-label="Quay phải" @click="nudge('pan', -STEP)"><AppIcon name="chevronRight" /></button>
      <span />
      <button class="btn-secondary h-11 w-11 px-0" :disabled="disabled" aria-label="Cúi xuống" @click="nudge('tilt', STEP)"><AppIcon name="chevronDown" /></button>
      <span />
    </div>

    <div class="space-y-5">
      <label class="block">
        <span class="flex justify-between text-xs"><span class="text-muted">Pan · servo ngang</span><span class="num font-medium text-ink">{{ pan }}°</span></span>
        <input v-model.number="pan" type="range" min="0" max="180" step="1" :disabled="disabled" class="mt-2 w-full accent-[#111827]" />
      </label>
      <label class="block">
        <span class="flex justify-between text-xs"><span class="text-muted">Tilt · servo dọc</span><span class="num font-medium text-ink">{{ tilt }}°</span></span>
        <input v-model.number="tilt" type="range" min="0" max="180" step="1" :disabled="disabled" class="mt-2 w-full accent-[#111827]" />
      </label>
    </div>
  </div>
</template>
