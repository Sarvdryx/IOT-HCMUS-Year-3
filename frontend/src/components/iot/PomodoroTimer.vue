<!-- Pomodoro cho phiên ngồi: đếm ngược tập trung và nghỉ, kiểm tra trước phiên, nhắc khi mỏi, lưu tiến độ trong trình duyệt. -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import AppIcon from '@/components/ui/AppIcon.vue'
import ToggleSwitch from '@/components/ui/ToggleSwitch.vue'
import { FATIGUE_REASON_TEXT, useFatigueMonitor } from '@/composables/useFatigueMonitor'
import { useToastStore } from '@/stores/toast'
import type { PostureReading } from '@/types/iot'
import { chime, closeAudio, unlockAudio } from '@/utils/chime'

const props = defineProps<{
  deviceOnline: boolean
  buzzerEnabled: boolean
  live: boolean
  reading: PostureReading | null
  minDistance: number
  minBrightness: number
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
}
interface SessionRecord {
  date: string
  endedAt: number
  plannedMin: number
  actualMin: number
  earlyByMin: number
  counted: boolean
}
interface Check {
  label: string
  ok: boolean
  hint: string
}

const KEY = 'postureai.pomodoro'
const SESSIONS_KEY = 'postureai.pomodoro.sessions'
const LIMITS = { focus: { min: 5, max: 120, step: 5 }, break: { min: 1, max: 30, step: 1 } }
const PRESETS = [
  { focus: 25, rest: 5 },
  { focus: 45, rest: 10 },
  { focus: 50, rest: 10 },
]
const COUNT_RATIO = 0.8

// Lấy ngày hôm nay dạng YYYY-MM-DD.
function today(): string {
  return new Date().toISOString().slice(0, 10)
}

// Đọc trạng thái đồng hồ đã lưu, thiếu thì dùng mặc định 25 và 5 phút.
function loadState(): Saved {
  const base: Saved = { focusMin: 25, breakMin: 5, phase: 'focus', running: false, endsAt: null, remaining: 25 * 60, useBuzzer: true }
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<Saved>
    return Object.fromEntries(Object.keys(base).map((k) => [k, raw[k as keyof Saved] ?? base[k as keyof Saved]])) as unknown as Saved
  } catch {
    return base
  }
}

// Đọc danh sách phiên tập trung đã ghi nhận.
function loadSessions(): SessionRecord[] {
  try {
    const v = JSON.parse(localStorage.getItem(SESSIONS_KEY) ?? '[]')
    return Array.isArray(v) ? (v as SessionRecord[]) : []
  } catch {
    return []
  }
}

const st = ref<Saved>(loadState())
const sessions = ref<SessionRecord[]>(loadSessions())
const now = ref(Date.now())
const checks = ref<Check[] | null>(null)
let tick: number | undefined

const total = computed(() => (st.value.phase === 'focus' ? st.value.focusMin : st.value.breakMin) * 60)
const left = computed(() => (st.value.running && st.value.endsAt ? Math.max(0, Math.round((st.value.endsAt - now.value) / 1000)) : st.value.remaining))
const pct = computed(() => Math.min(100, ((total.value - left.value) / total.value) * 100))
const clock = computed(() => `${String(Math.floor(left.value / 60)).padStart(2, '0')}:${String(left.value % 60).padStart(2, '0')}`)
const canBuzz = computed(() => props.deviceOnline && props.buzzerEnabled)
const doneToday = computed(() => sessions.value.filter((s) => s.date === today() && s.counted).length)
const resumable = computed(() => !st.value.running && left.value < total.value)
const failed = computed(() => checks.value?.filter((c) => !c.ok) ?? [])

watch(st, (v) => localStorage.setItem(KEY, JSON.stringify(v)), { deep: true })
watch(sessions, (v) => localStorage.setItem(SESSIONS_KEY, JSON.stringify(v.slice(-200))), { deep: true })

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
    if (r && props.live && st.value.running && st.value.phase === 'focus' && !prompt.value) fatigue.observe(r)
  },
)

// Ghi một phiên tập trung vừa kết thúc, chỉ tính nếu chạy đủ 80% thời lượng.
function recordFocus(elapsedS: number): void {
  if (elapsedS <= 0) return
  const planned = st.value.focusMin
  sessions.value.push({
    date: today(),
    endedAt: Date.now(),
    plannedMin: planned,
    actualMin: Math.round((elapsedS / 60) * 10) / 10,
    earlyByMin: Math.max(0, Math.round(((planned * 60 - elapsedS) / 60) * 10) / 10),
    counted: elapsedS >= planned * 60 * COUNT_RATIO,
  })
}

// Chuyển sang pha kế tiếp, báo hết giờ và chạy tiếp.
function advance(): void {
  const next: Phase = st.value.phase === 'focus' ? 'break' : 'focus'
  if (st.value.phase === 'focus') recordFocus(total.value)
  const secs = (next === 'focus' ? st.value.focusMin : st.value.breakMin) * 60
  Object.assign(st.value, { phase: next, remaining: secs, endsAt: st.value.running ? Date.now() + secs * 1000 : null })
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
  if (prompt.value && now.value >= prompt.value.endsAt) acceptPause()
  if (st.value.running && st.value.endsAt && now.value >= st.value.endsAt) advance()
}

// Chạy đồng hồ ngay.
function run(): void {
  checks.value = null
  Object.assign(st.value, { running: true, endsAt: Date.now() + left.value * 1000 })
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

onMounted(() => {
  onTick()
  tick = window.setInterval(onTick, 250)
})
onBeforeUnmount(() => {
  window.clearInterval(tick)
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
