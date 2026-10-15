<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import AppLogo from '@/components/AppLogo.vue'
import PostureIllustration from '@/components/PostureIllustration.vue'

const features = [
  { icon: 'bolt', text: 'Cảm biến IoT theo dõi tư thế theo thời gian thực' },
  { icon: 'chart', text: 'Phân tích AI & báo cáo sức khỏe cột sống' },
  { icon: 'shield', text: 'Dữ liệu được mã hóa & bảo mật tuyệt đối' },
]
</script>

<template>
  <div class="grid min-h-dvh lg:grid-cols-[1.05fr_1fr]">
    <!-- Brand / showcase panel -->
    <aside
      class="relative hidden overflow-hidden bg-gradient-to-br from-teal-950 via-teal-900 to-emerald-900 p-12 text-white lg:flex lg:flex-col"
    >
      <!-- decorative grid + blobs -->
      <div
        class="pointer-events-none absolute inset-0 opacity-[0.07]"
        style="
          background-image:
            linear-gradient(white 1px, transparent 1px), linear-gradient(90deg, white 1px, transparent 1px);
          background-size: 44px 44px;
        "
      />
      <div class="pointer-events-none absolute -left-24 -top-24 size-96 rounded-full bg-teal-500/20 blur-3xl" />
      <div class="pointer-events-none absolute -bottom-32 -right-20 size-[28rem] rounded-full bg-emerald-400/20 blur-3xl" />

      <AppLogo light class="relative" />

      <div class="relative flex flex-1 items-center justify-center py-10">
        <PostureIllustration />
      </div>

      <div class="relative space-y-6">
        <h2 class="max-w-md text-3xl font-bold leading-tight">
          Ngồi đúng hôm nay,<br />
          <span class="bg-gradient-to-r from-teal-200 to-emerald-300 bg-clip-text text-transparent">khỏe mạnh mai sau.</span>
        </h2>
        <ul class="space-y-3">
          <li v-for="f in features" :key="f.text" class="flex items-center gap-3 text-sm text-teal-50/90">
            <span class="grid size-8 place-items-center rounded-lg bg-white/10 text-teal-200 ring-1 ring-white/15">
              <AppIcon :name="f.icon" :size="16" />
            </span>
            {{ f.text }}
          </li>
        </ul>
      </div>
    </aside>

    <!-- Form panel -->
    <main class="relative flex items-center justify-center bg-gradient-to-b from-white to-slate-50 px-5 py-10 sm:px-10">
      <div class="pointer-events-none absolute right-0 top-0 h-64 w-64 rounded-full bg-teal-100/60 blur-3xl lg:hidden" />
      <div class="relative w-full max-w-md">
        <AppLogo class="mb-10 lg:hidden" />
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </div>
    </main>
  </div>
</template>
