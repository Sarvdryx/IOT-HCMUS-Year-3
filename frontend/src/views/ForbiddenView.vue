<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
</script>

<template>
  <div class="grid min-h-dvh place-items-center bg-slate-50 px-6">
    <div class="max-w-md animate-fade-up text-center">
      <div class="mx-auto mb-6 grid size-20 place-items-center rounded-3xl bg-amber-100 text-amber-600">
        <AppIcon name="shield" :size="40" />
      </div>
      <p class="text-sm font-bold uppercase tracking-widest text-amber-600">Lỗi 403</p>
      <h1 class="mt-2 text-3xl font-extrabold text-slate-900">Bạn không có quyền truy cập</h1>
      <p class="mt-3 text-slate-500">Trang này chỉ dành cho quản trị viên. Nếu bạn nghĩ đây là nhầm lẫn, hãy liên hệ người quản trị hệ thống.</p>
      <RouterLink :to="{ name: 'dashboard' }" class="btn-primary mx-auto mt-8 w-auto! px-6">Về trang tổng quan</RouterLink>
    </div>
  </div>
</template>
