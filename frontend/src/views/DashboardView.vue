<script setup lang="ts">
import { computed } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const greeting = computed(() => {
  const h = new Date().getHours()
  return h < 11 ? 'Chào buổi sáng' : h < 18 ? 'Chào buổi chiều' : 'Chào buổi tối'
})

// Placeholder widgets — will be bound to IoT posture streams in the next milestone.
const widgets = [
  { icon: 'chart', title: 'Điểm tư thế', value: '—', hint: 'Chưa có dữ liệu', tone: 'from-teal-500 to-emerald-500' },
  { icon: 'bolt', title: 'Thời gian ngồi', value: '—', hint: 'Chưa có dữ liệu', tone: 'from-sky-500 to-indigo-500' },
  { icon: 'alert', title: 'Cảnh báo hôm nay', value: '0', hint: 'Không có cảnh báo', tone: 'from-amber-400 to-orange-500' },
  { icon: 'heart', title: 'Chuỗi ngày tốt', value: '0', hint: 'Bắt đầu ngay hôm nay', tone: 'from-rose-400 to-pink-500' },
]
</script>

<template>
  <div class="space-y-8">
    <section class="animate-fade-up">
      <p class="text-sm font-medium text-teal-600">{{ greeting }},</p>
      <h1 class="text-3xl font-extrabold tracking-tight text-slate-900">{{ auth.displayName }} 👋</h1>
      <p class="mt-1 text-slate-500">Đây là bảng điều khiển sức khỏe tư thế của bạn.</p>
    </section>

    <section class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <article
        v-for="(w, i) in widgets"
        :key="w.title"
        class="card group animate-fade-up transition hover:-translate-y-0.5 hover:shadow-md"
        :style="{ animationDelay: `${i * 60}ms` }"
      >
        <div class="mb-4 grid size-11 place-items-center rounded-xl bg-gradient-to-br text-white shadow-md" :class="w.tone">
          <AppIcon :name="w.icon" />
        </div>
        <p class="text-sm font-medium text-slate-500">{{ w.title }}</p>
        <p class="mt-1 text-3xl font-bold text-slate-900">{{ w.value }}</p>
        <p class="mt-1 text-xs text-slate-400">{{ w.hint }}</p>
      </article>
    </section>

    <section
      class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-teal-900 via-teal-800 to-emerald-800 p-8 text-white shadow-xl"
    >
      <div class="pointer-events-none absolute -right-16 -top-16 size-64 rounded-full bg-emerald-400/20 blur-3xl" />
      <div class="relative max-w-xl">
        <span class="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold ring-1 ring-white/20">
          <AppIcon name="bolt" :size="14" /> Sắp ra mắt
        </span>
        <h2 class="mt-4 text-2xl font-bold">Kết nối thiết bị cảm biến tư thế</h2>
        <p class="mt-2 text-teal-50/80">
          Ghép nối thiết bị IoT của bạn để bắt đầu thu thập dữ liệu tư thế theo thời gian thực, nhận cảnh báo khi ngồi sai và báo cáo phân tích từ AI.
        </p>
        <button disabled class="mt-6 cursor-not-allowed rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-teal-800 opacity-80">
          Thêm thiết bị (sắp có)
        </button>
      </div>
    </section>
  </div>
</template>
