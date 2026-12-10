<!-- Ô nhập liệu có nhãn, lỗi và nút hiện mật khẩu. -->
<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import AppIcon from './AppIcon.vue'

const model = defineModel<string>({ required: true })

const props = withDefaults(
  defineProps<{
    label: string
    type?: 'text' | 'email' | 'password'
    placeholder?: string
    autocomplete?: string
    error?: string | null
    hint?: string
    required?: boolean
    disabled?: boolean
  }>(),
  { type: 'text', placeholder: '', autocomplete: 'off', error: null, hint: undefined, required: false, disabled: false },
)

const id = useId()
const reveal = ref(false)
const inputType = computed(() => (props.type === 'password' && reveal.value ? 'text' : props.type))
</script>

<template>
  <div class="space-y-2">
    <div class="flex items-baseline justify-between gap-3">
      <label :for="id" class="text-sm font-medium text-ink">
        {{ label }}<span v-if="required" class="text-muted"> *</span>
      </label>
      <slot name="label-action" />
    </div>

    <div class="relative">
      <input
        :id="id"
        v-model="model"
        :type="inputType"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :required="required"
        :disabled="disabled"
        :aria-invalid="!!error"
        :aria-describedby="error ? `${id}-err` : undefined"
        class="input disabled:bg-subtle disabled:text-muted"
        :class="[{ 'input-error': error }, type === 'password' ? 'pr-12' : '']"
      />
      <button
        v-if="type === 'password'"
        type="button"
        class="absolute top-1/2 right-1.5 grid size-8 -translate-y-1/2 place-items-center rounded-md text-muted transition-colors hover:bg-subtle hover:text-ink"
        :aria-label="reveal ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'"
        @click="reveal = !reveal"
      >
        <AppIcon :name="reveal ? 'eyeOff' : 'eye'" :size="18" />
      </button>
    </div>

    <p v-if="error" :id="`${id}-err`" class="flex items-center gap-1.5 text-[13px] text-alert">
      <AppIcon name="alert" :size="14" /> {{ error }}
    </p>
    <p v-else-if="hint" class="text-[13px] text-muted">{{ hint }}</p>
    <slot />
  </div>
</template>
