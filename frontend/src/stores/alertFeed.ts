// Theo dõi cảnh báo mới để hiện số chưa xem trên menu và thông báo nổi, có thể tắt bằng nút chuông.
import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { iotApi } from '@/api/iot'
import { ALERT_LABEL } from '@/constants/iot'
import { useToastStore } from '@/stores/toast'

const MUTE_KEY = 'postureai.alertsMuted'
const POLL_MS = 30_000

export const useAlertFeedStore = defineStore('alertFeed', () => {
  const toast = useToastStore()
  // Người dùng đã tắt chuông thông báo hay chưa.
  const muted = ref(localStorage.getItem(MUTE_KEY) === '1')
  watch(muted, (v) => localStorage.setItem(MUTE_KEY, v ? '1' : '0'))

  const unread = ref(0)
  // Tăng mỗi khi có cảnh báo mới lúc chuông bật.
  const tick = ref(0)
  const badge = computed(() => (muted.value ? 0 : unread.value))

  let seen: Set<string> | null = null
  let timer: number | undefined

  // Lấy cảnh báo gần nhất, báo những cái mới xuất hiện từ lần trước.
  async function poll(): Promise<void> {
    try {
      const list = await iotApi.alerts()
      unread.value = list.filter((a) => !a.acknowledged).length
      const fresh = seen ? list.filter((a) => !seen!.has(a.id)) : []
      seen = new Set(list.map((a) => a.id))
      if (!fresh.length || muted.value) return
      tick.value++
      const first = fresh[0]!
      toast.info(fresh.length === 1 ? `Cảnh báo mới: ${ALERT_LABEL[first.type]}` : `${fresh.length} cảnh báo mới, gần nhất: ${ALERT_LABEL[first.type]}`)
    } catch {
    }
  }

  // Bắt đầu hỏi server định kỳ.
  function start(): void {
    if (timer) return
    void poll()
    timer = window.setInterval(poll, POLL_MS)
  }

  // Dừng hỏi server và quên các cảnh báo đã thấy.
  function stop(): void {
    window.clearInterval(timer)
    timer = undefined
    seen = null
  }

  // Bật hoặc tắt chuông thông báo.
  function toggleMute(): void {
    muted.value = !muted.value
    toast.info(muted.value ? 'Đã tắt thông báo cảnh báo mới' : 'Đã bật thông báo cảnh báo mới')
  }

  // Cập nhật số chưa xem ngay sau khi người dùng đánh dấu đã xem.
  function markRead(n: number | 'all'): void {
    unread.value = n === 'all' ? 0 : Math.max(0, unread.value - n)
  }

  return { muted, unread, badge, tick, start, stop, poll, toggleMute, markRead }
})
