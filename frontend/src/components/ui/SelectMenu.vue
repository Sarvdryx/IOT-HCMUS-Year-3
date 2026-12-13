<!-- Ô chọn một giá trị theo theme của app thay cho select mặc định của trình duyệt, có điều hướng bằng bàn phím. -->
<script setup lang="ts" generic="T extends string">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from '@/components/ui/AppIcon.vue'

// Một lựa chọn, có thể kèm icon và số đếm.
export interface SelectOption<V extends string> {
  value: V
  label: string
  icon?: string
  count?: number
}

const model = defineModel<T>({ required: true })
const props = defineProps<{ options: SelectOption<T>[]; label: string; icon?: string }>()

const open = ref(false)
const active = ref(0)
const root = ref<HTMLElement | null>(null)
const list = ref<HTMLElement | null>(null)
const selected = computed(() => props.options.find((o) => o.value === model.value) ?? props.options[0])

// Mở hoặc đóng danh sách, khi mở thì đưa focus vào lựa chọn hiện tại.
async function toggle(): Promise<void> {
  open.value = !open.value
  if (!open.value) return
  active.value = Math.max(0, props.options.findIndex((o) => o.value === model.value))
  await nextTick()
  focusActive()
}

// Đưa focus vào lựa chọn đang được đánh dấu.
function focusActive(): void {
  list.value?.querySelectorAll<HTMLButtonElement>('[role="option"]')[active.value]?.focus()
}

// Chọn một giá trị và đóng danh sách.
function pick(v: T): void {
  model.value = v
  open.value = false
  root.value?.querySelector<HTMLButtonElement>('button')?.focus()
}

// Di chuyển giữa các lựa chọn bằng phím mũi tên, Home và End.
function onListKey(e: KeyboardEvent): void {
  const n = props.options.length
  const next = { ArrowDown: active.value + 1, ArrowUp: active.value - 1, Home: 0, End: n - 1 }[e.key]
  if (next === undefined) return
  e.preventDefault()
  active.value = (next + n) % n
  focusActive()
}

// Đóng danh sách khi bấm ra ngoài.
function onDocDown(e: PointerEvent): void {
  if (root.value && !root.value.contains(e.target as Node)) open.value = false
}
// Đóng danh sách khi nhấn Esc.
function onKey(e: KeyboardEvent): void {
  if (e.key === 'Escape') {
    open.value = false
    root.value?.querySelector<HTMLButtonElement>('button')?.focus()
  }
}
watch(open, (v) => {
  if (v) {
    document.addEventListener('pointerdown', onDocDown)
    document.addEventListener('keydown', onKey)
  } else {
    document.removeEventListener('pointerdown', onDocDown)
    document.removeEventListener('keydown', onKey)
  }
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocDown)
  document.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div ref="root" class="relative">
    <button
      type="button"
      class="inline-flex h-9 items-center gap-2 rounded-md border border-line bg-surface px-3 text-[13px] font-medium text-ink transition-colors hover:bg-subtle"
      :class="open ? 'border-ink/40' : ''"
      :aria-label="`${label}: ${selected?.label ?? ''}`"
      aria-haspopup="listbox"
      :aria-expanded="open"
      @click="toggle"
    >
      <AppIcon v-if="selected?.icon ?? icon" :name="(selected?.icon ?? icon)!" :size="16" class="text-muted" />
      <span>{{ selected?.label }}</span>
      <AppIcon name="chevronDown" :size="14" class="text-muted transition-transform" :class="open ? 'rotate-180' : ''" />
    </button>

    <div
      v-if="open"
      ref="list"
      role="listbox"
      :aria-label="label"
      class="absolute top-full left-0 z-30 mt-2 min-w-full w-max rounded-md border border-line bg-surface p-1"
      @keydown="onListKey"
    >
      <button
        v-for="(o, i) in options"
        :key="o.value"
        type="button"
        role="option"
        :aria-selected="o.value === model"
        :tabindex="i === active ? 0 : -1"
        class="flex h-9 w-full items-center gap-2.5 rounded-md px-3 text-left text-[13px] transition-colors outline-none hover:bg-subtle focus-visible:bg-subtle"
        :class="o.value === model ? 'font-medium text-ink' : 'text-muted hover:text-ink'"
        @click="pick(o.value)"
        @focus="active = i"
      >
        <AppIcon v-if="o.icon" :name="o.icon" :size="16" :class="o.value === model ? 'text-ink' : 'text-muted'" />
        <span class="flex-1 whitespace-nowrap">{{ o.label }}</span>
        <span v-if="o.count !== undefined" class="num text-xs text-muted">{{ o.count }}</span>
        <AppIcon name="check" :size="14" :class="o.value === model ? 'text-ink' : 'invisible'" />
      </button>
    </div>
  </div>
</template>
