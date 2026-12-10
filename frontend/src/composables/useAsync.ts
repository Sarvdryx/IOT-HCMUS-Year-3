// Tải dữ liệu bất đồng bộ kèm trạng thái đang tải và lỗi.
import { ref, shallowRef, type Ref, type ShallowRef } from 'vue'
import { getErrorMessage } from '@/api/errors'

// Bọc một hàm tải dữ liệu, gọi lại run để làm mới.
export function useAsync<T>(fn: () => Promise<T>, { immediate = true } = {}): {
  data: ShallowRef<T | null>
  loading: Ref<boolean>
  error: Ref<string | null>
  run: () => Promise<void>
} {
  const data = shallowRef<T | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  // Chạy hàm tải và cập nhật trạng thái.
  async function run(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      data.value = await fn()
    } catch (err) {
      error.value = getErrorMessage(err)
    } finally {
      loading.value = false
    }
  }

  if (immediate) void run()
  return { data, loading, error, run }
}
