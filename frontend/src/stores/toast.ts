import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastKind = 'success' | 'error' | 'info'
export interface Toast {
  id: number
  kind: ToastKind
  text: string
}

export const useToastStore = defineStore('toast', () => {
  const items = ref<Toast[]>([])
  let seq = 0

  function dismiss(id: number): void {
    items.value = items.value.filter((t) => t.id !== id)
  }

  function push(kind: ToastKind, text: string, ms = 4000): void {
    const id = ++seq
    items.value = [...items.value.slice(-2), { id, kind, text }] // max 3 on screen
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
