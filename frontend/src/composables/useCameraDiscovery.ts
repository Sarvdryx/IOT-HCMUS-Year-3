import { onMounted, onUnmounted, ref } from 'vue'
import { cameraApi, type DiscoveredCamera } from '@/api/camera'
import { getErrorMessage } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

export function useCameraDiscovery() {
  const auth = useAuthStore()
  const cameras = ref<DiscoveredCamera[]>([])
  const error = ref('')
  const listening = ref(false)
  const port = ref(4210)
  const checked = ref(false)
  const controller = new AbortController()
  let timer: ReturnType<typeof setTimeout> | undefined
  let disposed = false

  async function poll(): Promise<void> {
    if (disposed || !auth.isAdmin) return
    try {
      const response = await cameraApi.discover(controller.signal)
      if (disposed || !auth.isAdmin) return
      cameras.value = response.cameras
      listening.value = response.listening
      port.value = response.port
      error.value = response.error ?? ''
    } catch (err) {
      if (disposed) return
      cameras.value = []
      listening.value = false
      error.value = getErrorMessage(err)
    } finally {
      if (!disposed) {
        checked.value = true
        if (auth.isAdmin) timer = setTimeout(poll, 2000)
      }
    }
  }

  onMounted(poll)
  onUnmounted(() => {
    disposed = true
    clearTimeout(timer)
    controller.abort()
  })

  return { cameras, error, listening, port, checked }
}
