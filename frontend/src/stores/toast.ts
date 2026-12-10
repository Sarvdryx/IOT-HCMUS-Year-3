// Store thông báo nổi.
import { defineStore } from 'pinia'
import { ref } from 'vue'

// Loại thông báo.
export type ToastKind = 'success' | 'error' | 'info'
// Một thông báo.
export interface Toast {
  id: number
  kind: ToastKind
  text: string
}

// Danh sách thông báo và hành động.
export const useToastStore = defineStore('toast', () => {
  const items = ref<Toast[]>([])
  let seq = 0

  // Ẩn một thông báo.
  function dismiss(id: number): void {
    items.value = items.value.filter((t) => t.id !== id)
  }

  // Hiện thông báo mới, tự ẩn sau vài giây.
  function push(kind: ToastKind, text: string, ms = 4000): void {
    const id = ++seq
    items.value = [...items.value.slice(-2), { id, kind, text }]
    window.setTimeout(() => dismiss(id), ms)
  }

  return {
    items,
    dismiss,
    success: (t: string) => push('success', t),
    error: (t: string) => push('error', t, 6000),
    info: (t: string) => push('info', t),
  }
})
