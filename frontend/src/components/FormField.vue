<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import AppIcon from './AppIcon.vue'

const model = defineModel<string>({ required: true })

const props = withDefaults(
  defineProps<{
    label: string
    type?: 'text' | 'email' | 'password'
    icon?: string
    placeholder?: string
    autocomplete?: string
    error?: string | null
    hint?: string
    required?: boolean
  }>(),
  { type: 'text', icon: undefined, placeholder: '', autocomplete: 'off', error: null, hint: undefined, required: false },
)

const id = useId()
const reveal = ref(false)
const inputType = computed(() => (props.type === 'password' && reveal.value ? 'text' : props.type))
</script>

<template>
  <div class="space-y-1.5">
    <label :for="id" class="block text-sm font-medium text-slate-700">
      {{ label }}<span v-if="required" class="text-rose-500"> *</span>
    </label>

    <div
      class="group relative flex items-center rounded-xl border bg-white transition-all duration-200 focus-within:ring-4"
      :class="
        error
          ? 'border-rose-300 focus-within:border-rose-400 focus-within:ring-rose-500/15'
          : 'border-slate-200 hover:border-slate-300 focus-within:border-teal-500 focus-within:ring-teal-500/15'
      "
    >
      <span
        v-if="icon"
        class="pointer-events-none pl-3.5 transition-colors"
        :class="error ? 'text-rose-400' : 'text-slate-400 group-focus-within:text-teal-600'"
      >
        <AppIcon :name="icon" :size="18" />
      </span>

      <input
        :id="id"
        v-model="model"
        :type="inputType"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :required="required"
        :aria-invalid="!!error"
        :aria-describedby="error ? `${id}-err` : undefined"
        class="w-full rounded-xl bg-transparent px-3.5 py-3 text-[15px] text-slate-800 placeholder:text-slate-400 focus:outline-none"
      />

      <button
        v-if="type === 'password'"
        type="button"
        class="mr-2 rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
        :aria-label="reveal ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'"
        @click="reveal = !reveal"
      >
        <AppIcon :name="reveal ? 'eyeOff' : 'eye'" :size="18" />
      </button>
    </div>

    <p v-if="error" :id="`${id}-err`" class="flex items-center gap-1 text-xs font-medium text-rose-600">
      <AppIcon name="alert" :size="14" /> {{ error }}
    </p>
    <p v-else-if="hint" class="text-xs text-slate-500">{{ hint }}</p>
    <slot />
  </div>
</template>
