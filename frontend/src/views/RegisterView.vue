<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import AppIcon from '@/components/AppIcon.vue'
import FormField from '@/components/FormField.vue'
import PasswordStrength from '@/components/PasswordStrength.vue'
import { homeFor } from '@/router/helpers'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const form = reactive({ full_name: '', email: '', username: '', password: '', confirm: '' })
type Field = keyof typeof form
const errors = reactive<Record<Field, string | null>>({ full_name: null, email: null, username: null, password: null, confirm: null })
const agreed = ref(false)
const serverError = ref<string | null>(null)
const loading = ref(false)
const shakeKey = ref(0)

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const USERNAME_RE = /^[a-zA-Z0-9_.-]{3,100}$/

// Mirrors backend Pydantic rules for instant feedback (server remains the source of truth).
function validate(): boolean {
  errors.full_name = form.full_name.length > 255 ? 'Tối đa 255 ký tự' : null
  errors.email = EMAIL_RE.test(form.email.trim()) ? null : 'Email không hợp lệ'
  errors.username = USERNAME_RE.test(form.username.trim())
    ? null
    : 'Từ 3–100 ký tự, chỉ gồm chữ, số và _ . -'
  errors.password =
    form.password.length < 8
      ? 'Mật khẩu tối thiểu 8 ký tự'
      : new TextEncoder().encode(form.password).length > 72
        ? 'Mật khẩu tối đa 72 byte'
        : !/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)
          ? 'Cần ít nhất 1 chữ cái và 1 chữ số'
          : null
  errors.confirm = form.confirm === form.password ? null : 'Mật khẩu xác nhận không khớp'
  return Object.values(errors).every((e) => e === null)
}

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
    const user = await auth.register({
      email: form.email.trim(),
      username: form.username.trim(),
      full_name: form.full_name.trim() || null,
      password: form.password,
    })
    await router.replace(homeFor(user.role))
  } catch (err) {
    serverError.value = getErrorMessage(err, 'Đăng ký thất bại')
    shakeKey.value++
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="animate-fade-up">
    <div class="mb-7">
      <span class="mb-3 inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-700 ring-1 ring-teal-600/15">
        <AppIcon name="heart" :size="14" /> Bắt đầu hành trình sức khỏe
      </span>
      <h1 class="text-3xl font-extrabold tracking-tight text-slate-900">Tạo tài khoản</h1>
      <p class="mt-2 text-slate-500">Chỉ mất 30 giây để kết nối thiết bị và nhận phân tích tư thế đầu tiên.</p>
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

    <form class="space-y-4" novalidate @submit.prevent="onSubmit">
      <FormField v-model="form.full_name" label="Họ và tên" icon="badge" placeholder="Nguyễn Văn A" autocomplete="name" :error="errors.full_name" />

      <div class="grid gap-4 sm:grid-cols-2">
        <FormField v-model="form.email" label="Email" type="email" icon="mail" placeholder="you@example.com" autocomplete="email" :error="errors.email" required />
        <FormField v-model="form.username" label="Tên đăng nhập" icon="user" placeholder="nguyenvana" autocomplete="username" :error="errors.username" required />
      </div>

      <FormField
        v-model="form.password"
        label="Mật khẩu"
        type="password"
        icon="lock"
        placeholder="Tối thiểu 8 ký tự"
        autocomplete="new-password"
        :error="errors.password"
        required
      >
        <PasswordStrength :password="form.password" />
      </FormField>

      <FormField
        v-model="form.confirm"
        label="Xác nhận mật khẩu"
        type="password"
        icon="lock"
        placeholder="Nhập lại mật khẩu"
        autocomplete="new-password"
        :error="errors.confirm"
        required
      />

      <label class="flex cursor-pointer select-none items-start gap-3 pt-1 text-sm text-slate-600">
        <input v-model="agreed" type="checkbox" class="mt-0.5 size-4 cursor-pointer rounded border-slate-300 accent-teal-600" />
        <span>Tôi đồng ý với <a href="#" class="font-medium text-teal-600 hover:underline">Điều khoản</a> và <a href="#" class="font-medium text-teal-600 hover:underline">Chính sách quyền riêng tư</a>.</span>
      </label>

      <button type="submit" class="btn-primary mt-6" :disabled="loading">
        <AppIcon v-if="loading" name="spinner" :size="18" :stroke="2.5" />
        {{ loading ? 'Đang tạo tài khoản…' : 'Tạo tài khoản' }}
      </button>
    </form>

    <p class="mt-8 text-center text-sm text-slate-600">
      Đã có tài khoản?
      <RouterLink :to="{ name: 'login' }" class="font-semibold text-teal-600 underline-offset-4 transition hover:text-teal-700 hover:underline">
        Đăng nhập
      </RouterLink>
    </p>
  </div>
</template>
