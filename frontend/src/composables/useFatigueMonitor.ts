// Theo dõi mỏi trong pha tập trung: nhắc nhẹ khi ngồi sai nhiều, đề nghị tạm dừng khi mỏi rõ.
import { ref } from 'vue'
import type { PostureReading } from '@/types/iot'

export type FatigueReason = 'bad' | 'drowsy' | 'slumped'

export const FATIGUE_REASON_TEXT: Record<FatigueReason, string> = {
  bad: 'Hơn một nửa thời gian 5 phút qua bạn ngồi sai, và tình trạng kéo dài đã 2 phút',
  drowsy: 'Bạn có dấu hiệu buồn ngủ: gật gù nhiều lần trong 10 phút qua',
  slumped: 'Hệ thống phát hiện bạn gục xuống bàn',
}

const WINDOW_S = 300
const WARMUP_S = 480
const TAIL_S = 180
const MIN_PRESENT_S = 180
const NUDGE_RATIO = 0.3
const NUDGE_COOLDOWN_S = 300
const NUDGE_SHOW_S = 60
const BREAK_RATIO = 0.5
const BREAK_HOLD_S = 120
const DROWSY_GAP_S = 60
const DROWSY_WINDOW_S = 600
const DROWSY_EPISODES = 2
const PROMPT_S = 15

interface Sample {
  t: number
  dt: number
  kind: 'good' | 'bad' | 'away'
}

interface Options {
  minDistance: () => number
  elapsedS: () => number
  leftS: () => number
  onNudge: () => void
  onPrompt: () => void
}

// Tạo bộ theo dõi mỏi dựa trên cửa sổ 5 phút số đo gần nhất.
export function useFatigueMonitor(opts: Options) {
  const nudge = ref<{ text: string; at: number } | null>(null)
  const prompt = ref<{ reason: FatigueReason; endsAt: number } | null>(null)
  let samples: Sample[] = []
  let lastSampleT = 0
  let holdSince: number | null = null
  let drowsyOn = false
  let drowsyOffAt: number | null = null
  let drowsyEpisodes: number[] = []
  let slumpedOn = false
  let lastNudge = 0

  // Xóa bộ đếm đề nghị tạm dừng, xóa luôn mọi số đo nếu full.
  function reset(full: boolean): void {
    holdSince = null
    drowsyEpisodes = []
    if (!full) return
    samples = []
    lastSampleT = 0
    drowsyOn = false
    drowsyOffAt = null
    slumpedOn = false
    lastNudge = 0
    nudge.value = null
    prompt.value = null
  }

  // Hiện đề nghị tạm dừng với lý do cho trước.
  function trigger(reason: FatigueReason): void {
    reset(false)
    nudge.value = null
    prompt.value = { reason, endsAt: Date.now() + PROMPT_S * 1000 }
    opts.onPrompt()
  }

  // Người dùng chọn làm tiếp sau đề nghị tạm dừng.
  function dismissPrompt(): void {
    prompt.value = null
    reset(false)
    lastNudge = Date.now()
  }

  // Ẩn lời nhắc nhẹ khi đã hiện đủ lâu.
  function expire(now: number): void {
    if (nudge.value && now - nudge.value.at > NUDGE_SHOW_S * 1000) nudge.value = null
  }

  // Ghi nhận đợt buồn ngủ và gục bàn mới từ cảnh báo của AI, trả về true nếu vừa gục.
  function trackAlerts(r: PostureReading, t: number): boolean {
    const alerts = r.ai?.active_alerts ?? []
    const drowsy = alerts.includes('drowsy')
    const sameEpisode = drowsyOffAt !== null && t - drowsyOffAt < DROWSY_GAP_S * 1000
    if (drowsy && !drowsyOn && !sameEpisode) drowsyEpisodes.push(t)
    if (!drowsy && drowsyOn) drowsyOffAt = t
    drowsyOn = drowsy
    drowsyEpisodes = drowsyEpisodes.filter((x) => t - x <= DROWSY_WINDOW_S * 1000)
    const slumped = alerts.includes('slumped')
    const rise = slumped && !slumpedOn
    slumpedOn = slumped
    return rise
  }

  // Tính số giây có mặt và tỉ lệ ngồi sai trong cửa sổ hiện tại.
  function badRatio(): { present: number; ratio: number } {
    let present = 0
    let bad = 0
    for (const s of samples) {
      if (s.kind === 'away') continue
      present += s.dt
      if (s.kind === 'bad') bad += s.dt
    }
    return { present, ratio: present ? bad / present : 0 }
  }

  // Phân loại một số đo mới và quyết định có nhắc hay đề nghị tạm dừng không.
  function observe(r: PostureReading): void {
    const t = Date.now()
    const dt = lastSampleT ? Math.min(5, (t - lastSampleT) / 1000) : 1
    lastSampleT = t
    const close = r.distance_cm !== null && r.distance_cm > 0 && r.distance_cm < opts.minDistance()
    const kind: Sample['kind'] = r.status === 'away' ? 'away' : r.status === 'bad' || close ? 'bad' : 'good'
    samples.push({ t, dt, kind })
    samples = samples.filter((s) => t - s.t <= WINDOW_S * 1000)
    const slumpRise = trackAlerts(r, t)

    if (opts.elapsedS() < WARMUP_S || opts.leftS() <= TAIL_S) {
      holdSince = null
      return
    }
    if (slumpRise) return trigger('slumped')
    if (drowsyEpisodes.length >= DROWSY_EPISODES) return trigger('drowsy')

    const { present, ratio } = badRatio()
    if (present < MIN_PRESENT_S) {
      holdSince = null
      return
    }
    if (ratio >= BREAK_RATIO) {
      holdSince ??= t
      if (t - holdSince >= BREAK_HOLD_S * 1000) return trigger('bad')
    } else {
      holdSince = null
    }
    if (ratio >= NUDGE_RATIO && t - lastNudge >= NUDGE_COOLDOWN_S * 1000) {
      lastNudge = t
      nudge.value = { text: `${Math.round(ratio * 100)}% thời gian 5 phút qua bạn ngồi sai. Chỉnh lại tư thế nhé`, at: t }
      opts.onNudge()
    }
  }

  return { nudge, prompt, reset, observe, dismissPrompt, expire }
}
