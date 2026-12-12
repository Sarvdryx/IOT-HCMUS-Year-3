<!-- Ô chọn ngày theo theme của app: nút mở lịch tháng, đánh dấu ngày có cảnh báo, không chọn được ngày tương lai. -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import { fmtDayLong, toYmd } from '@/utils/format'

// Đánh dấu một ngày: tổng số và số chưa xem.
export interface DayMark {
  count: number
  unread: number
}

const props = defineProps<{
  modelValue: string
  max?: string
  marks?: Record<string, DayMark>
  label?: string
}>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const open = ref(false)
const root = ref<HTMLElement | null>(null)
const grid = ref<HTMLElement | null>(null)
// Tháng đang xem trong lịch, ngày 1 của tháng.
const view = ref(new Date(`${props.modelValue.slice(0, 7)}-01T00:00:00`))
const today = toYmd(new Date())

const WEEKDAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN']

const monthLabel = computed(() => `Tháng ${view.value.getMonth() + 1}, ${view.value.getFullYear()}`)

// Các ô của tháng bắt đầu từ thứ Hai, ô trống đầu tháng là null.
const cells = computed(() => {
  const y = view.value.getFullYear()
  const m = view.value.getMonth()
  const lead = (new Date(y, m, 1).getDay() + 6) % 7
  const total = new Date(y, m + 1, 0).getDate()
  const out: (string | null)[] = Array.from({ length: lead }, () => null)
  for (let d = 1; d <= total; d++) out.push(toYmd(new Date(y, m, d)))
  return out
})

const canNext = computed(() => {
  if (!props.max) return true
  const next = new Date(view.value.getFullYear(), view.value.getMonth() + 1, 1)
  return toYmd(next) <= props.max
})

// Chuyển lịch sang tháng trước hoặc tháng sau.
function shiftMonth(n: number): void {
  view.value = new Date(view.value.getFullYear(), view.value.getMonth() + n, 1)
}

// Kiểm tra ngày có nằm sau ngày tối đa không.
const disabled = (ymd: string) => !!props.max && ymd > props.max

// Chọn một ngày và đóng lịch.
function pick(ymd: string): void {
  if (disabled(ymd)) return
  emit('update:modelValue', ymd)
  open.value = false
}

// Chọn ngày hôm nay.
function goToday(): void {
  pick(props.max && today > props.max ? props.max : today)
}

// Mở lịch ở đúng tháng của ngày đang chọn và đưa focus vào ngày đó.
async function toggle(): Promise<void> {
  open.value = !open.value
  if (!open.value) return
  view.value = new Date(`${props.modelValue.slice(0, 7)}-01T00:00:00`)
  await nextTick()
  grid.value?.querySelector<HTMLButtonElement>('[aria-current="date"], [data-selected="true"]')?.focus()
}

// Đóng lịch khi bấm ra ngoài.
function onDocDown(e: PointerEvent): void {
  if (root.value && !root.value.contains(e.target as Node)) open.value = false
}
// Đóng lịch khi nhấn Esc.
function onKey(e: KeyboardEvent): void {
  if (e.key === 'Escape') open.value = false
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

// Nhãn đọc màn hình cho một ô ngày.
function cellLabel(ymd: string): string {
  const m = props.marks?.[ymd]
  const extra = m?.count ? `, ${m.count} cảnh báo${m.unread ? `, ${m.unread} chưa xem` : ''}` : ''
  return `${fmtDayLong(ymd)}${extra}`
}
</script>

<template>
  <div ref="root" class="relative">
    <button
      type="button"
      class="inline-flex h-9 items-center gap-2 rounded-md border border-line bg-surface px-3 text-[13px] font-medium text-ink transition-colors hover:bg-subtle"
      :aria-label="`${label ?? 'Chọn ngày'}: ${fmtDayLong(modelValue)}`"
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="toggle"
    >
      <AppIcon name="calendar" :size="16" class="text-muted" />
      <span class="num">{{ fmtDayLong(modelValue) }}</span>
    </button>

    <div
      v-if="open"
      role="dialog"
      :aria-label="label ?? 'Chọn ngày'"
      class="absolute top-full left-0 z-30 mt-2 w-[19rem] rounded-md border border-line bg-surface p-4"
    >
      <div class="flex items-center justify-between">
        <p class="text-[13px] font-semibold text-ink">{{ monthLabel }}</p>
        <div class="flex gap-1">
          <button type="button" class="grid size-8 place-items-center rounded-md text-muted hover:bg-subtle hover:text-ink" aria-label="Tháng trước" @click="shiftMonth(-1)">
            <AppIcon name="chevronLeft" :size="16" />
          </button>
          <button
            type="button"
            class="grid size-8 place-items-center rounded-md text-muted hover:bg-subtle hover:text-ink disabled:pointer-events-none disabled:opacity-30"
            aria-label="Tháng sau"
            :disabled="!canNext"
            @click="shiftMonth(1)"
          >
            <AppIcon name="chevronRight" :size="16" />
          </button>
        </div>
      </div>

      <div class="mt-3 grid grid-cols-7 text-center">
        <span v-for="w in WEEKDAYS" :key="w" class="eyebrow py-1">{{ w }}</span>
      </div>
      <div ref="grid" class="mt-1 grid grid-cols-7 gap-1">
        <template v-for="(ymd, i) in cells" :key="ymd ?? `e${i}`">
          <span v-if="!ymd" />
          <button
            v-else
            type="button"
            class="relative flex h-9 flex-col items-center justify-center rounded-md text-[13px] transition-colors num"
            :class="[
              ymd === modelValue
                ? 'bg-ink font-semibold text-white'
                : disabled(ymd)
                  ? 'cursor-not-allowed text-muted/40'
                  : 'text-ink hover:bg-subtle',
              ymd === today && ymd !== modelValue ? 'border border-ink/40' : '',
            ]"
            :disabled="disabled(ymd)"
            :data-selected="ymd === modelValue"
            :aria-current="ymd === modelValue ? 'date' : undefined"
            :aria-label="cellLabel(ymd)"
            @click="pick(ymd)"
          >
            {{ Number(ymd.slice(8)) }}
            <span
              v-if="marks?.[ymd]?.count"
              class="absolute bottom-1 h-[3px] w-3 rounded-md"
              :class="marks[ymd]!.unread ? (ymd === modelValue ? 'bg-white' : 'bg-alert') : ymd === modelValue ? 'bg-white/50' : 'bg-muted/40'"
            />
          </button>
        </template>
      </div>

      <div class="mt-4 flex items-center justify-between border-t border-line pt-3">
        <div class="flex items-center gap-3 text-[11px] text-muted">
          <span class="flex items-center gap-1.5"><span class="h-[3px] w-3 rounded-md bg-alert" />Chưa xem</span>
          <span class="flex items-center gap-1.5"><span class="h-[3px] w-3 rounded-md bg-muted/40" />Đã xem</span>
        </div>
        <button type="button" class="rounded-md px-2 py-1 text-[13px] font-medium text-ink hover:bg-subtle" @click="goToday">Hôm nay</button>
      </div>
    </div>
  </div>
</template>
