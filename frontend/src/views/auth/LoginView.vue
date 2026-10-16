<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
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

// Messages carried over from other flows (reset done / session expired).
const notice = typeof route.query.notice === 'string' ? route.query.notice : null
const NOTICES: Record<string, string> = {
  'password-reset': 'Mật khẩu đã được đặt lại. Hãy đăng nhập bằng mật khẩu mới.',
  'session-expired': 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.',
}

function validate(): boolean {
  errors.identifier = form.identifier.trim() ? null : 'Nhập email hoặc tên đăng nhập'
  errors.password = form.password ? null : 'Nhập mật khẩu'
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
    form.password = ''
    shakeKey.value++
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <p class="eyebrow">Đăng nhập</p>
    <h1 class="mt-3 text-2xl font-semibold tracking-tight text-ink">Chào mừng trở lại</h1>
    <p class="mt-2 text-[15px] text-muted">Tiếp tục theo dõi tư thế và sức khỏe của bạn.</p>

    <div class="mt-8 space-y-4">
      <FormAlert v-if="notice && NOTICES[notice]" kind="success">{{ NOTICES[notice] }}</FormAlert>
      <FormAlert v-if="serverError" :key="shakeKey">{{ serverError }}</FormAlert>
    </div>

    <form class="mt-6 space-y-5" novalidate @submit.prevent="onSubmit">
      <FormField
        v-model="form.identifier"
        label="Email hoặc tên đăng nhập"
        placeholder="you@example.com"
        autocomplete="username"
        :error="errors.identifier"
      />
      <FormField
        v-model="form.password"
        label="Mật khẩu"
        type="password"
        placeholder="••••••••"
        autocomplete="current-password"
        :error="errors.password"
      >
        <template #label-action>
          <RouterLink :to="{ name: 'forgot-password', query: form.identifier.includes('@') ? { email: form.identifier.trim() } : {} }" class="text-[13px] font-medium text-muted underline-offset-4 hover:text-ink hover:underline">
            Quên mật khẩu?
          </RouterLink>
        </template>
      </FormField>

      <button type="submit" class="btn-primary btn-block mt-2" :disabled="loading">
        <AppIcon v-if="loading" name="spinner" :size="16" :stroke="2.25" />
        {{ loading ? 'Đang đăng nhập…' : 'Đăng nhập' }}
      </button>
    </form>

    <p class="mt-10 border-t border-line pt-6 text-sm text-muted">
      Chưa có tài khoản?
      <RouterLink :to="{ name: 'register', query: route.query.redirect ? { redirect: route.query.redirect } : {} }" class="font-medium text-ink underline underline-offset-4">Tạo tài khoản</RouterLink>
    </p>
  </div>
</template>
