<!-- Trang Đăng ký. -->
<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
import PasswordStrength from '@/components/ui/PasswordStrength.vue'
import { homeFor } from '@/router/helpers'
import { useAuthStore } from '@/stores/auth'
import { EMAIL_RE, USERNAME_RE, passwordError } from '@/utils/validation'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const form = reactive({ full_name: '', email: '', username: '', password: '', confirm: '' })
// Tên các trường form.
type Field = keyof typeof form
const errors = reactive<Record<Field, string | null>>({ full_name: null, email: null, username: null, password: null, confirm: null })
const agreed = ref(false)
const serverError = ref<string | null>(null)
const loading = ref(false)
const shakeKey = ref(0)

// Kiểm tra form.
function validate(): boolean {
  errors.full_name = form.full_name.length > 255 ? 'Tối đa 255 ký tự' : null
  errors.email = EMAIL_RE.test(form.email.trim()) ? null : 'Email không hợp lệ'
  errors.username = USERNAME_RE.test(form.username.trim()) ? null : '3–100 ký tự: chữ, số và _ . -'
  errors.password = passwordError(form.password)
  errors.confirm = form.confirm === form.password ? null : 'Mật khẩu xác nhận không khớp'
  return Object.values(errors).every((e) => e === null)
}

// Đăng ký.
async function onSubmit(): Promise<void> {
  serverError.value = null
  if (!validate()) return
  if (!agreed.value) {
    serverError.value = 'Vui lòng đồng ý với điều khoản sử dụng.'
    shakeKey.value++
    return
  }
  loading.value = true
  try {
    await auth.register({
      email: form.email.trim(),
      username: form.username.trim(),
      full_name: form.full_name.trim() || null,
      password: form.password,
    })
    const r = route.query.redirect
    await router.replace(typeof r === 'string' && r.startsWith('/') && !r.startsWith('//') ? r : homeFor())
  } catch (err) {
    serverError.value = getErrorMessage(err, 'Đăng ký thất bại')
    shakeKey.value++
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <p class="eyebrow">Tạo tài khoản</p>
    <h1 class="mt-3 text-2xl font-semibold tracking-tight text-ink">Bắt đầu theo dõi tư thế</h1>
    <p class="mt-2 text-[15px] text-muted">Tạo tài khoản rồi ghép nối thiết bị ESP32-CAM của bạn.</p>

    <FormAlert v-if="serverError" :key="shakeKey" class="mt-8">{{ serverError }}</FormAlert>

    <form class="mt-6 space-y-5" novalidate @submit.prevent="onSubmit">
      <FormField v-model="form.full_name" label="Họ và tên" placeholder="Nguyễn Văn A" autocomplete="name" :error="errors.full_name" />
      <FormField v-model="form.email" label="Email" type="email" placeholder="you@example.com" autocomplete="email" :error="errors.email" required />
      <FormField
        v-model="form.username"
        label="Tên đăng nhập"
        placeholder="nguyenvana"
        autocomplete="username"
        :error="errors.username"
        hint="Chữ, số và _ . -"
        required
      />
      <FormField v-model="form.password" label="Mật khẩu" type="password" autocomplete="new-password" :error="errors.password" required>
        <PasswordStrength :password="form.password" />
      </FormField>
      <FormField v-model="form.confirm" label="Xác nhận mật khẩu" type="password" autocomplete="new-password" :error="errors.confirm" required />

      <label class="flex cursor-pointer items-start gap-3 text-sm text-muted select-none">
        <input v-model="agreed" type="checkbox" class="mt-0.5 size-4 cursor-pointer accent-[#111827]" />
        <span>Tôi đồng ý với <a href="#" class="text-ink underline underline-offset-4">Điều khoản</a> và <a href="#" class="text-ink underline underline-offset-4">Chính sách quyền riêng tư</a>.</span>
      </label>

      <button type="submit" class="btn-primary btn-block" :disabled="loading">
        <AppIcon v-if="loading" name="spinner" :size="16" :stroke="2.25" />
        {{ loading ? 'Đang tạo tài khoản…' : 'Tạo tài khoản' }}
      </button>
    </form>

    <p class="mt-10 border-t border-line pt-6 text-sm text-muted">
      Đã có tài khoản?
      <RouterLink :to="{ name: 'login' }" class="font-medium text-ink underline underline-offset-4">Đăng nhập</RouterLink>
    </p>
  </div>
</template>
