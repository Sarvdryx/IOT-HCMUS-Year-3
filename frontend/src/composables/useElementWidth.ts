// Theo dõi độ rộng phần tử để biểu đồ SVG vẽ đúng pixel.
import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

// Trả về độ rộng hiện tại của phần tử.
export function useElementWidth(el: Ref<HTMLElement | null>, fallback = 600): Ref<number> {
  const width = ref(fallback)
  let ro: ResizeObserver | null = null
  onMounted(() => {
    if (!el.value) return
    width.value = el.value.clientWidth || fallback
    ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width
      if (w) width.value = Math.round(w)
    })
    ro.observe(el.value)
  })
  onBeforeUnmount(() => ro?.disconnect())
  return width
}
