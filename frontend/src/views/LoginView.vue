<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import AppIcon from '@/components/AppIcon.vue'
import FormField from '@/components/FormField.vue'
import { homeFor } from '@/router/helpers'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const form = reactive({ identifier: '', password: '' })
const errors = reactive<{ identifier: string | null; password: string | null }>({ identifier: null, password: null })
const serverError = ref<string | null>(null)
const loading = ref(false)
const shakeKey = ref(0)

function validate(): boolean {
  errors.identifier = form.identifier.trim() ? null : 'Vui lòng nhập email hoặc tên đăng nhập'
  errors.password = form.password ? null : 'Vui lòng nhập mật khẩu'
  return !errors.identifier && !errors.password
}

/** Only follow same-app redirects (prevents open-redirect via ?redirect=https://evil). */
function safeRedirect(): string | null {
  const r = route.query.redirect
  return typeof r === 'string' && r.startsWith('/') && !r.startsWith('//') ? r : null
}

async function onSubmit(): Promise<void> {
  serverError.value = null
  if (!validate()) return
  loading.value = true
  try {
    const user = await auth.login({ identifier: form.identifier.trim(), password: form.password })
    await router.replace(safeRedirect() ?? homeFor(user.role))
  } catch (err) {
    serverError.value = getErrorMessage(err, 'Đăng nhập thất bại')
    shakeKey.value++
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="animate-fade-up">
    <div class="mb-8">
      <h1 class="text-3xl font-extrabold tracking-tight text-slate-900">Chào mừng trở lại 👋</h1>
      <p class="mt-2 text-slate-500">Đăng nhập để tiếp tục theo dõi tư thế và sức khỏe của bạn.</p>
    </div>

    <div
      v-if="serverError"
      :key="shakeKey"
      role="alert"
      class="mb-5 flex animate-shake items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
    >
      <AppIcon name="alert" :size="18" class="mt-0.5 shrink-0" />
      <span>{{ serverError }}</span>
    </div>

    <form class="space-y-5" novalidate @submit.prevent="onSubmit">
      <FormField
        v-model="form.identifier"
        label="Email hoặc tên đăng nhập"
        icon="mail"
        placeholder="you@example.com"
        autocomplete="username"
        :error="errors.identifier"
        required
      />
      <FormField
        v-model="form.password"
        label="Mật khẩu"
        type="password"
        icon="lock"
        placeholder="••••••••"
        autocomplete="current-password"
        :error="errors.password"
        required
      />

      <button type="submit" class="btn-primary" :disabled="loading">
        <AppIcon v-if="loading" name="spinner" :size="18" :stroke="2.5" />
        {{ loading ? 'Đang đăng nhập…' : 'Đăng nhập' }}
      </button>
    </form>

    <div class="my-8 flex items-center gap-3 text-xs font-medium uppercase tracking-wider text-slate-400">
      <span class="h-px flex-1 bg-slate-200" /> hoặc <span class="h-px flex-1 bg-slate-200" />
    </div>

    <p class="text-center text-sm text-slate-600">
      Chưa có tài khoản?
      <RouterLink
        :to="{ name: 'register', query: route.query }"
        class="font-semibold text-teal-600 underline-offset-4 transition hover:text-teal-700 hover:underline"
      >
        Tạo tài khoản miễn phí
      </RouterLink>
    </p>
  </div>
</template>
