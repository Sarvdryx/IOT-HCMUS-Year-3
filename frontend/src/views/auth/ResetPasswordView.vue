<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi } from '@/api/auth'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
import PasswordStrength from '@/components/ui/PasswordStrength.vue'
import { useAuthStore } from '@/stores/auth'
import { passwordError } from '@/utils/validation'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const token = typeof route.query.token === 'string' ? route.query.token : ''
type State = 'checking' | 'ready' | 'invalid'
const state = ref<State>('checking')
const invalidReason = ref('')
const emailHint = ref<string | null>(null)

const form = reactive({ password: '', confirm: '' })
const errors = reactive<{ password: string | null; confirm: string | null }>({ password: null, confirm: null })
const serverError = ref<string | null>(null)
const loading = ref(false)

onMounted(async () => {
  // (Token stays in the URL so a reload still works; nginx sends Referrer-Policy
  //  strict-origin-when-cross-origin, so it never leaks to third-party hosts.)
  if (!token) {
    state.value = 'invalid'
    invalidReason.value = 'Liên kết thiếu mã đặt lại.'
    return
  }
  try {
    const res = await authApi.verifyResetToken(token)
    emailHint.value = res.email_hint
    state.value = 'ready'
  } catch (err) {
    state.value = 'invalid'
    invalidReason.value = getErrorMessage(err)
  }
})

async function onSubmit(): Promise<void> {
  serverError.value = null
  errors.password = passwordError(form.password)
  errors.confirm = form.confirm === form.password ? null : 'Mật khẩu xác nhận không khớp'
  if (errors.password || errors.confirm) return
  loading.value = true
  try {
    await authApi.resetPassword(token, form.password)
    auth.clear() // any session in this browser was revoked server-side
    await router.replace({ name: 'login', query: { notice: 'password-reset' } })
  } catch (err) {
    const msg = getErrorMessage(err)
    // Token died between page load and submit (expired / used in another tab).
    if (/liên kết/i.test(msg)) {
      state.value = 'invalid'
      invalidReason.value = msg
    } else {
      serverError.value = msg
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <div v-if="state === 'checking'" class="flex items-center gap-3 text-sm text-muted">
      <AppIcon name="spinner" :size="18" /> Đang kiểm tra liên kết…
    </div>

    <template v-else-if="state === 'invalid'">
      <div class="grid size-12 place-items-center rounded-md border border-alert/40 text-alert"><AppIcon name="alert" :size="22" /></div>
      <h1 class="mt-6 text-2xl font-semibold tracking-tight text-ink">Liên kết không dùng được</h1>
      <p class="mt-3 text-[15px] leading-relaxed text-muted">{{ invalidReason }}</p>
      <div class="mt-8 flex flex-col gap-3">
        <RouterLink :to="{ name: 'forgot-password' }" class="btn-primary btn-block">Yêu cầu liên kết mới</RouterLink>
        <RouterLink :to="{ name: 'login' }" class="btn-ghost btn-block">Về trang đăng nhập</RouterLink>
      </div>
    </template>

    <template v-else>
      <p class="eyebrow">Khôi phục tài khoản</p>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-ink">Đặt mật khẩu mới</h1>
      <p class="mt-2 text-[15px] text-muted">
        Cho tài khoản <span class="font-medium text-ink">{{ emailHint }}</span>. Sau khi đổi, mọi thiết bị đang đăng nhập sẽ bị đăng xuất.
      </p>

      <FormAlert v-if="serverError" class="mt-8">{{ serverError }}</FormAlert>

      <form class="mt-6 space-y-5" novalidate @submit.prevent="onSubmit">
        <FormField v-model="form.password" label="Mật khẩu mới" type="password" autocomplete="new-password" :error="errors.password" required>
          <PasswordStrength :password="form.password" />
        </FormField>
        <FormField v-model="form.confirm" label="Xác nhận mật khẩu mới" type="password" autocomplete="new-password" :error="errors.confirm" required />
        <button type="submit" class="btn-primary btn-block" :disabled="loading">
          <AppIcon v-if="loading" name="spinner" :size="16" :stroke="2.25" />
          {{ loading ? 'Đang lưu…' : 'Đặt mật khẩu mới' }}
        </button>
      </form>
    </template>
  </div>
</template>
