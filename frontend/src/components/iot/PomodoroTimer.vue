<!-- Pomodoro cho phiên ngồi: đếm ngược tập trung và nghỉ, kiểm tra trước phiên, nhắc khi mỏi, ghi phiên lên backend, đồng bộ giữa các tab. -->
<script lang="ts">
// Đã kiểm tra pha hết giờ trong lần tải trang này chưa, giữ qua các lần chuyển trang trong app.
let checkedThisLoad = false
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { FATIGUE_REASON_TEXT, useFatigueMonitor } from '@/composables/useFatigueMonitor'
import { useToastStore } from '@/stores/toast'
import type { PomodoroRules, PostureReading } from '@/types/iot'
import { chime, closeAudio, unlockAudio } from '@/utils/chime'

const props = defineProps<{
  deviceOnline: boolean
  buzzerEnabled: boolean
  live: boolean
  reading: PostureReading | null
  minDistance: number
  minBrightness: number
  // Hệ số tua đồng hồ khi bật chế độ demo, bình thường là 1.
  speed: number
  rules: PomodoroRules
}>()
const toast = useToastStore()

type Phase = 'focus' | 'break'
interface Saved {
  focusMin: number
  breakMin: number
  phase: Phase
  running: boolean
  endsAt: number | null
  remaining: number
  useBuzzer: boolean
  startedAt: number | null
}
interface Check {
  label: string
  ok: boolean
  hint: string
}

const KEY = 'postureai.pomodoro'
const LOCK = 'postureai.pomodoro.leader'
const MIN_RECORD_S = 60
const R = props.rules
const LIMITS = {
  focus: { min: R.focus_min, max: R.focus_max, step: R.focus_step },
  break: { min: R.break_min, max: R.break_max, step: R.break_step },
}
const PRESETS = R.presets.map(([focus, rest]) => ({ focus, rest }))

// Đọc trạng thái đồng hồ đã lưu, thiếu thì dùng thời lượng mặc định trong config.
function loadState(): Saved {
  const base: Saved = {
    focusMin: R.focus_default, breakMin: R.break_default, phase: 'focus', running: false, endsAt: null,
    remaining: R.focus_default * 60, useBuzzer: true, startedAt: null,
  }
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<Saved>
    return Object.fromEntries(Object.keys(base).map((k) => [k, raw[k as keyof Saved] ?? base[k as keyof Saved]])) as unknown as Saved
  } catch {
    return base
  }
}

const st = ref<Saved>(loadState())
const doneToday = ref(0)
const now = ref(Date.now())
const checks = ref<Check[] | null>(null)
// Chỉ một tab giữ khóa được tự chuyển pha, ghi phiên, hú còi và theo dõi mỏi; các tab khác chỉ hiển thị.
const leader = ref(!('locks' in navigator))
let tick: number | undefined
let releaseLock: (() => void) | null = null
const lockAbort = new AbortController()

const total = computed(() => (st.value.phase === 'focus' ? st.value.focusMin : st.value.breakMin) * 60)
const left = computed(() => (st.value.running && st.value.endsAt ? Math.max(0, Math.round(((st.value.endsAt - now.value) * props.speed) / 1000)) : st.value.remaining))
const pct = computed(() => Math.min(100, ((total.value - left.value) / total.value) * 100))
const clock = computed(() => `${String(Math.floor(left.value / 60)).padStart(2, '0')}:${String(left.value % 60).padStart(2, '0')}`)
const canBuzz = computed(() => props.deviceOnline && props.buzzerEnabled)
const resumable = computed(() => !st.value.running && left.value < total.value)
const failed = computed(() => checks.value?.filter((c) => !c.ok) ?? [])

watch(st, (v) => localStorage.setItem(KEY, JSON.stringify(v)), { deep: true })
watch(() => props.speed, (next, prev) => {
  const s = st.value
  if (!s.running || !s.endsAt) return
  const leftS = Math.max(0, ((s.endsAt - Date.now()) * prev) / 1000)
  s.endsAt = Date.now() + (leftS * 1000) / next
})

// Hú còi trên thiết bị nếu người dùng bật và thiết bị đang trực tuyến.
async function buzz(): Promise<void> {
  if (!st.value.useBuzzer || !canBuzz.value) return
  try {
    await iotApi.buzzerTest()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

const fatigue = useFatigueMonitor({
  minDistance: () => props.minDistance,
  elapsedS: () => total.value - left.value,
  leftS: () => left.value,
  onNudge: () => chime(1),
  onPrompt: () => {
    chime()
    void buzz()
  },
})
const { nudge, prompt } = fatigue
const promptLeft = computed(() => (prompt.value ? Math.max(0, Math.ceil((prompt.value.endsAt - now.value) / 1000)) : 0))

watch(
  () => props.reading,
  (r) => {
    if (r && leader.value && props.live && st.value.running && st.value.phase === 'focus' && !prompt.value) fatigue.observe(r)
  },
)

// Đếm số phiên đã hoàn thành hôm nay từ backend.
async function loadDoneToday(): Promise<void> {
  try {
    doneToday.value = (await iotApi.focusSessions()).completed
  } catch {
    doneToday.value = 0
  }
}

// Gửi phiên tập trung vừa kết thúc lên backend, bỏ qua phiên dưới một phút và phiên chạy ở chế độ demo.
function recordFocus(elapsedS: number, endedAt = Date.now()): void {
  const startedAt = st.value.startedAt
  st.value.startedAt = null
  if (!startedAt || elapsedS < MIN_RECORD_S) return
  if (props.speed > 1) {
    if (elapsedS >= st.value.focusMin * 60 * R.complete_ratio) doneToday.value += 1
    return
  }
  iotApi.recordFocus({
    started_at: new Date(startedAt).toISOString(),
    ended_at: new Date(Math.max(endedAt, startedAt)).toISOString(),
    planned_min: st.value.focusMin,
    actual_min: Math.round((elapsedS / 60) * 10) / 10,
  })
    .then((s) => { if (s.completed) doneToday.value += 1 })
    .catch((err) => toast.error(getErrorMessage(err)))
}

// Chuyển sang pha kế tiếp, báo hết giờ và chạy tiếp, ghi phiên với đúng giờ hết hạn.
function advance(): void {
  const endedAt = st.value.endsAt ?? Date.now()
  const next: Phase = st.value.phase === 'focus' ? 'break' : 'focus'
  if (st.value.phase === 'focus') recordFocus(total.value, endedAt)
  const secs = (next === 'focus' ? st.value.focusMin : st.value.breakMin) * 60
  Object.assign(st.value, { phase: next, remaining: secs, endsAt: st.value.running ? Date.now() + (secs * 1000) / props.speed : null })
  fatigue.reset(true)
  chime()
  toast.info(next === 'break' ? 'Hết giờ tập trung, đứng dậy nghỉ một chút' : 'Hết giờ nghỉ, quay lại làm việc')
  void buzz()
}

// Kiểm tra tư thế, khoảng cách và ánh sáng trước khi bắt đầu phiên tập trung.
function preflight(): Check[] {
  const r = props.reading
  const away = !r || r.status === 'away'
  const dist = r?.distance_cm ?? null
  return [
    {
      label: 'Tư thế',
      ok: !!r && r.status === 'good',
      hint: away ? 'Camera chưa thấy bạn, hãy ngồi vào giữa khung hình' : 'Ngồi thẳng lưng, đưa đầu về sau trước khi bắt đầu',
    },
    {
      label: 'Khoảng cách',
      ok: dist === null || dist <= 0 || dist >= props.minDistance,
      hint: `Đang cách thiết bị ${dist ?? 0} cm, nên lùi ra ít nhất ${props.minDistance} cm`,
    },
    {
      label: 'Ánh sáng',
      ok: !!r && r.environment !== 'poor' && r.brightness >= props.minBrightness,
      hint: 'Phòng hơi tối, bật thêm đèn để camera nhận diện chính xác',
    },
  ]
}

// Cập nhật đồng hồ, ẩn lời nhắc hết hạn và chuyển pha khi hết giờ.
function onTick(): void {
  now.value = Date.now()
  fatigue.expire(now.value)
  if (!leader.value) return
  if (prompt.value && now.value >= prompt.value.endsAt) acceptPause()
  if (st.value.running && st.value.endsAt && now.value >= st.value.endsAt) advance()
}

// Chạy đồng hồ ngay.
function run(): void {
  checks.value = null
  if (st.value.phase === 'focus' && !st.value.startedAt) st.value.startedAt = Date.now()
  Object.assign(st.value, { running: true, endsAt: Date.now() + (left.value * 1000) / props.speed })
}

// Bắt đầu hoặc tiếp tục, kiểm tra trước nếu là phiên tập trung mới.
function start(): void {
  unlockAudio()
  if (st.value.phase !== 'focus' || resumable.value) return run()
  const result = preflight()
  if (result.every((c) => c.ok)) return run()
  checks.value = result
}

// Đóng bảng kiểm tra mà chưa chạy.
function postpone(): void {
  checks.value = null
}

// Tạm dừng đồng hồ.
function pause(): void {
  fatigue.reset(false)
  Object.assign(st.value, { remaining: left.value, running: false, endsAt: null })
}

// Đồng ý tạm dừng theo đề nghị của bộ theo dõi mỏi.
function acceptPause(): void {
  prompt.value = null
  pause()
}

// Đặt lại về đầu pha tập trung và ghi nhận phiên đang dở.
function reset(): void {
  checks.value = null
  if (st.value.phase === 'focus') recordFocus(total.value - left.value)
  Object.assign(st.value, { phase: 'focus', running: false, endsAt: null, remaining: st.value.focusMin * 60 })
  fatigue.reset(true)
}

// Đổi thời lượng một pha, cập nhật luôn thời gian còn lại nếu pha đó chưa chạy.
function setMinutes(phase: Phase, value: number): void {
  const lim = LIMITS[phase]
  const v = Math.min(lim.max, Math.max(lim.min, value))
  const fresh = !st.value.running && st.value.phase === phase && !resumable.value
  if (phase === 'focus') st.value.focusMin = v
  else st.value.breakMin = v
  if (fresh) st.value.remaining = v * 60
}

// Áp một cặp thời lượng tập trung và nghỉ có sẵn.
function applyPreset(p: { focus: number; rest: number }): void {
  setMinutes('focus', p.focus)
  setMinutes('break', p.rest)
}

// Mở lại trang khi pha đang chạy đã hết giờ lúc mọi tab đều đóng: hủy pha đó, không ghi phiên. Chuyển trang trong app không tính là đóng.
function dropExpired(): void {
  const s = st.value
  if (!s.running || !s.endsAt || Date.now() < s.endsAt) return
  const wasFocus = s.phase === 'focus'
  Object.assign(s, { phase: 'focus', running: false, endsAt: null, remaining: s.focusMin * 60, startedAt: null })
  toast.info(wasFocus ? 'Phiên tập trung đã hết giờ khi trang đóng nên không được tính' : 'Giờ nghỉ đã kết thúc khi trang đóng')
}

// Nhận trạng thái đồng hồ mà tab khác vừa lưu.
function onStorage(e: StorageEvent): void {
  if (e.key !== KEY) return
  const before = st.value.phase
  st.value = loadState()
  if (before !== st.value.phase) void loadDoneToday()
}

onMounted(() => {
  void loadDoneToday()
  window.addEventListener('storage', onStorage)
  // Chỉ lần gắn đầu tiên sau khi tải trang mới được hủy pha hết giờ.
  const freshLoad = !checkedThisLoad
  checkedThisLoad = true
  // Nhận vai tab chính, kiểm tra pha hết giờ nếu đây là tab đầu tiên mở lại.
  const lead = (first: boolean) => new Promise<void>((resolve) => {
    if (first) dropExpired()
    leader.value = true
    releaseLock = resolve
    onTick()
  })
  if ('locks' in navigator) {
    navigator.locks
      .request(LOCK, { ifAvailable: true }, (lock) => (lock ? lead(freshLoad) : 'busy'))
      .then((r) => {
        if (r === 'busy') return navigator.locks.request(LOCK, { signal: lockAbort.signal }, () => lead(false))
      })
      .catch(() => undefined)
  } else if (freshLoad) {
    dropExpired()
  }
  onTick()
  tick = window.setInterval(onTick, 250)
})
onBeforeUnmount(() => {
  window.clearInterval(tick)
  window.removeEventListener('storage', onStorage)
  lockAbort.abort()
  releaseLock?.()
  closeAudio()
})
</script>

<template>
  <div class="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
    <div>
      <p class="eyebrow flex items-center gap-2">
        <span class="size-2 rounded-md" :class="st.phase === 'focus' ? 'bg-ink' : 'bg-safe'" />
        {{ st.phase === 'focus' ? 'Tập trung' : 'Nghỉ giải lao' }}
        <span class="text-muted">· {{ st.running ? 'đang chạy' : 'tạm dừng' }}</span>
        <span v-if="speed > 1" class="num text-alert">· Demo ×{{ speed }}</span>
      </p>
      <p class="num mt-4 text-6xl font-semibold tracking-tight text-ink" aria-live="off">{{ clock }}</p>
      <div class="mt-5 h-1.5 bg-subtle">
        <div class="h-full transition-[width] duration-300" :class="st.phase === 'focus' ? 'bg-ink' : 'bg-safe'" :style="{ width: `${pct}%` }" />
      </div>
      <div class="mt-6 flex flex-wrap gap-3">
        <button class="btn-primary" :disabled="st.running || !!checks" @click="start">
          <AppIcon name="play" :size="16" /> {{ resumable ? 'Tiếp tục' : 'Bắt đầu' }}
        </button>
        <button class="btn-secondary" :disabled="!st.running" @click="pause"><AppIcon name="pause" :size="16" /> Tạm dừng</button>
        <button class="btn-ghost" @click="reset"><AppIcon name="refresh" :size="16" /> Đặt lại</button>
      </div>

      <div v-if="checks" class="mt-6 rounded-md border border-alert/40 p-6" role="alertdialog" aria-labelledby="preflight-title">
        <p id="preflight-title" class="text-sm font-semibold text-ink">Trước khi bắt đầu, còn {{ failed.length }} điều chưa ổn</p>
        <ul class="mt-4 space-y-3">
          <li v-for="c in failed" :key="c.label" class="flex gap-3 text-sm">
            <AppIcon name="alert" :size="16" class="mt-0.5 shrink-0 text-alert" />
            <span>
              <span class="font-medium text-ink">{{ c.label }}</span>
              <span class="text-muted"> · {{ c.hint }}</span>
            </span>
          </li>
        </ul>
        <div class="mt-5 flex flex-wrap gap-3">
          <button class="btn-primary" @click="run">Đã hiểu, bắt đầu</button>
          <button class="btn-ghost" @click="postpone">Hoãn</button>
        </div>
      </div>

      <div v-if="prompt" class="mt-6 rounded-md border border-alert/40 p-6" role="alertdialog" aria-labelledby="fatigue-title">
        <p id="fatigue-title" class="text-sm font-semibold text-ink">Nên tạm dừng nghỉ một chút</p>
        <p class="mt-2 text-sm text-muted">{{ FATIGUE_REASON_TEXT[prompt.reason] }}</p>
        <div class="mt-5 flex flex-wrap items-center gap-3">
          <button class="btn-primary" @click="acceptPause"><AppIcon name="pause" :size="16" /> Tạm dừng</button>
          <button class="btn-secondary" @click="fatigue.dismissPrompt()">Tiếp tục</button>
          <span class="num text-xs text-muted">Tự tạm dừng sau {{ promptLeft }} giây</span>
        </div>
      </div>

      <div v-else-if="nudge" class="mt-6 flex items-start justify-between gap-4 rounded-md border border-line p-4">
        <p class="flex gap-3 text-sm text-ink">
          <AppIcon name="info" :size="16" class="mt-0.5 shrink-0 text-alert" />
          {{ nudge.text }}
        </p>
        <button class="btn-ghost h-7 shrink-0 px-2 text-xs" @click="nudge = null">Đóng</button>
      </div>

      <p class="mt-4 text-[13px] text-muted">Hoàn thành hôm nay: <span class="num font-medium text-ink">{{ doneToday }}</span> phiên tập trung</p>
    </div>

    <div class="space-y-6 lg:border-l lg:border-line lg:pl-10">
      <div v-for="ph in (['focus', 'break'] as const)" :key="ph" class="flex items-center justify-between gap-4">
        <span class="text-sm font-medium text-ink">{{ ph === 'focus' ? 'Thời gian tập trung' : 'Thời gian nghỉ' }}</span>
        <div class="flex items-center gap-2">
          <button
            class="btn-secondary size-9 p-0"
            :aria-label="`Giảm ${ph === 'focus' ? 'thời gian tập trung' : 'thời gian nghỉ'}`"
            :disabled="(ph === 'focus' ? st.focusMin : st.breakMin) <= LIMITS[ph].min"
            @click="setMinutes(ph, (ph === 'focus' ? st.focusMin : st.breakMin) - LIMITS[ph].step)"
          >
            −
          </button>
          <span class="num w-16 text-center text-sm text-ink">{{ ph === 'focus' ? st.focusMin : st.breakMin }} phút</span>
          <button
            class="btn-secondary size-9 p-0"
            :aria-label="`Tăng ${ph === 'focus' ? 'thời gian tập trung' : 'thời gian nghỉ'}`"
            :disabled="(ph === 'focus' ? st.focusMin : st.breakMin) >= LIMITS[ph].max"
            @click="setMinutes(ph, (ph === 'focus' ? st.focusMin : st.breakMin) + LIMITS[ph].step)"
          >
            +
          </button>
        </div>
      </div>

      <div class="flex flex-wrap gap-2">
        <button
          v-for="p in PRESETS"
          :key="p.focus"
          class="h-8 rounded-md border px-3 text-[13px] font-medium transition-colors"
          :class="st.focusMin === p.focus && st.breakMin === p.rest ? 'border-ink bg-ink text-white' : 'border-line text-muted hover:text-ink'"
          @click="applyPreset(p)"
        >
          {{ p.focus }} / {{ p.rest }}
        </button>
      </div>

      <div class="flex items-center justify-between gap-6 border-t border-line pt-6">
        <div>
          <p class="text-sm font-medium text-ink">Hú còi trên thiết bị</p>
          <p class="text-xs text-muted">
            {{ !deviceOnline ? 'Thiết bị chưa trực tuyến: chỉ phát âm báo trên trình duyệt' : !buzzerEnabled ? 'Còi đang tắt trong Cài đặt, tab Cảnh báo' : 'Bíp 2 giây khi hết giờ hoặc khi đề nghị tạm dừng' }}
          </p>
        </div>
        <ToggleSwitch v-model="st.useBuzzer" label="Hú còi trên thiết bị" :disabled="!canBuzz" />
      </div>
    </div>
  </div>
</template>
