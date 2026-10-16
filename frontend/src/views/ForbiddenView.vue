<script setup lang="ts">
import AppIcon from '@/components/ui/AppIcon.vue'
import AppLogo from '@/components/ui/AppLogo.vue'
</script>

<template>
  <div class="grid min-h-dvh place-items-center bg-canvas px-4">
    <div class="w-full max-w-md rounded-md border border-line bg-surface p-10">
      <AppLogo compact />
      <p class="eyebrow mt-10">Lỗi 403</p>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-ink">Bạn không có quyền truy cập</h1>
      <p class="mt-3 text-[15px] leading-relaxed text-muted">Trang này chỉ dành cho quản trị viên. Nếu đây là nhầm lẫn, hãy liên hệ người quản trị hệ thống.</p>
      <RouterLink :to="{ name: 'dashboard' }" class="btn-primary mt-8"><AppIcon name="arrowLeft" :size="16" /> Về trang tổng quan</RouterLink>
    </div>
  </div>
</template>
