<!-- Bố cục các trang đăng nhập, đăng ký, quên mật khẩu. -->
<script setup lang="ts">
import CameraFeed from '@/components/iot/CameraFeed.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import AppLogo from '@/components/ui/AppLogo.vue'

const DEMO_KP = {
  head: { x: 0.53, y: 0.24 },
  neck: { x: 0.51, y: 0.37 },
  l_shoulder: { x: 0.37, y: 0.43 },
  r_shoulder: { x: 0.65, y: 0.42 },
  mid_hip: { x: 0.5, y: 0.8 },
  l_hip: { x: 0.42, y: 0.8 },
  r_hip: { x: 0.58, y: 0.8 },
}

const specs = [
  { icon: 'camera', k: 'ESP32-CAM', v: 'Nhận diện khung xương qua camera, góc cổ & vai' },
  { icon: 'ruler', k: 'Cảm biến siêu âm', v: 'Đo khoảng cách từ người tới thiết bị' },
  { icon: 'bulb', k: 'LED RGB + còi chíp', v: 'Phản hồi tức thì ngay trên bàn học' },
]
</script>

<template>
  <div class="grid min-h-dvh bg-canvas lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
    <aside class="hidden flex-col border-r border-line p-12 lg:flex xl:p-16">
      <AppLogo />

      <div class="mt-16 max-w-xl">
        <p class="eyebrow">Smart Posture & Health Monitoring</p>
        <h2 class="mt-4 text-3xl leading-tight font-semibold tracking-tight text-ink">
          Camera và cảm biến theo dõi tư thế ngồi,<br />phân tích và cảnh báo theo thời gian thực
        </h2>
      </div>

      <div class="bento mt-12 grid-cols-3">
        <div class="col-span-3 p-2">
          <CameraFeed :keypoints="DEMO_KP" status="good" :neck-angle="12.4" paused />
        </div>
        <div v-for="s in specs" :key="s.k" class="p-6">
          <AppIcon :name="s.icon" :size="18" class="text-ink" />
          <p class="mt-4 text-sm font-semibold text-ink">{{ s.k }}</p>
          <p class="mt-1 text-[13px] leading-relaxed text-muted">{{ s.v }}</p>
        </div>
      </div>

      <p class="mt-auto pt-12 text-xs text-muted">© {{ new Date().getFullYear() }} PostureAI · Dự án IoT</p>
    </aside>

    <main class="flex items-center justify-center bg-surface px-4 py-12 sm:px-12">
      <div class="w-full max-w-sm">
        <AppLogo class="mb-12 lg:hidden" />
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </div>
    </main>
  </div>
</template>
