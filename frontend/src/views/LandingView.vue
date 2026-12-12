<!-- Trang chủ: một khung toàn màn hình chung nền, mô hình 3D lệch trái, slogan và một nút lệch phải. -->
<script setup lang="ts">
import HeroRobot from '@/components/landing/HeroRobot.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import AppLogo from '@/components/ui/AppLogo.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
</script>

<template>
  <div class="hero-grid relative min-h-dvh overflow-hidden bg-surface">
    <div class="absolute inset-x-0 top-0 h-[60dvh] lg:inset-y-0 lg:right-auto lg:h-auto lg:w-[60%]">
      <HeroRobot />
    </div>

    <div class="pointer-events-none relative mx-auto flex min-h-dvh max-w-[88rem] flex-col px-8 py-10 sm:px-16 lg:px-20 lg:py-12">
      <RouterLink to="/" class="pointer-events-auto self-start"><AppLogo /></RouterLink>
      <div class="mt-[50dvh] max-w-xl pb-10 lg:my-auto lg:ml-auto lg:w-[40%] lg:pb-0">
        <h1 class="text-[clamp(2.5rem,4.6vw,5.5rem)] leading-[0.95] font-semibold tracking-tight text-ink uppercase">
          <span class="block whitespace-nowrap">Your posture,</span>
          <span class="block whitespace-nowrap text-data">Our priority</span>
        </h1>
        <p class="mt-6 max-w-md text-[17px] leading-relaxed text-muted">Thiết bị giám sát thông minh giúp bạn thay đổi thói quen tư thế</p>
        <RouterLink :to="auth.isAuthenticated ? { name: 'dashboard' } : { name: 'login' }" class="btn-primary pointer-events-auto mt-10">
          Tìm hiểu ngay <AppIcon name="chevronRight" :size="16" />
        </RouterLink>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Lưới dữ liệu mảnh màu xanh phủ toàn khung. */
.hero-grid {
  background-image:
    linear-gradient(to right, rgb(14 165 233 / 0.07) 1px, transparent 1px),
    linear-gradient(to bottom, rgb(14 165 233 / 0.07) 1px, transparent 1px);
  background-size: 40px 40px;
}
</style>
