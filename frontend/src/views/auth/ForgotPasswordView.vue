<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { useRoute } from 'vue-router'
import { authApi } from '@/api/auth'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
import { EMAIL_RE } from '@/utils/validation'

const route = useRoute()
const email = ref(typeof route.query.email === 'string' ? route.query.email : '')
const error = ref<string | null>(null)
const serverError = ref<string | null>(null)
const loading = ref(false)
const sentTo = ref<string | null>(null)

// Prevent hammering the button; server also rate-limits (per IP and per account).
const COOLDOWN = 60
const cooldown = ref(0)
let timer: number | undefined
function startCooldown(): void {
  cooldown.value = COOLDOWN
  window.clearInterval(timer)
  timer = window.setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0) window.clearInterval(timer)
  }, 1000)
}
onBeforeUnmount(() => window.clearInterval(timer))

async function onSubmit(): Promise<void> {
  serverError.value = null
  error.value = EMAIL_RE.test(email.value.trim()) ? null : 'Email không hợp lệ'
  if (error.value || cooldown.value > 0) return
  loading.value = true
  try {
    await authApi.forgotPassword(email.value.trim())
    // Same screen whether or not the account exists (the server answers identically too).
    sentTo.value = email.value.trim()
    startCooldown()
  } catch (err) {
    serverError.value = getErrorMessage(err)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div>
    <RouterLink :to="{ name: 'login' }" class="btn-ghost -ml-3 mb-8"><AppIcon name="arrowLeft" :size="16" /> Đăng nhập</RouterLink>

    <template v-if="!sentTo">
      <p class="eyebrow">Khôi phục tài khoản</p>
      <h1 class="mt-3 text-2xl font-semibold tracking-tight text-ink">Quên mật khẩu?</h1>
      <p class="mt-2 text-[15px] leading-relaxed text-muted">Nhập email đã đăng ký. Chúng tôi sẽ gửi liên kết đặt lại mật khẩu, có hiệu lực trong 30 phút.</p>

      <FormAlert v-if="serverError" class="mt-8">{{ serverError }}</FormAlert>

      <form class="mt-6 space-y-5" novalidate @submit.prevent="onSubmit">
        <FormField v-model="email" label="Email" type="email" placeholder="you@example.com" autocomplete="email" :error="error" />
        <button type="submit" class="btn-primary btn-block" :disabled="loading">
          <AppIcon v-if="loading" name="spinner" :size="16" :stroke="2.25" />
          {{ loading ? 'Đang gửi…' : 'Gửi liên kết đặt lại' }}
        </button>
      </form>
    </template>

    <template v-else>
      <div class="grid size-12 place-items-center rounded-md border border-line"><AppIcon name="mail" :size="22" /></div>
      <h1 class="mt-6 text-2xl font-semibold tracking-tight text-ink">Kiểm tra hộp thư</h1>
      <p class="mt-3 text-[15px] leading-relaxed text-muted">
        Nếu <span class="font-medium text-ink">{{ sentTo }}</span> đã được đăng ký, bạn sẽ nhận được email kèm liên kết đặt lại mật khẩu trong vài phút.
      </p>
      <ul class="mt-6 space-y-2 border-t border-line pt-6 text-sm text-muted">
        <li>· Không thấy email? Kiểm tra thư mục <span class="text-ink">Spam / Quảng cáo</span>.</li>
        <li>· Liên kết chỉ dùng được <span class="text-ink">một lần</span> và hết hạn sau 30 phút.</li>
        <li>· Gửi lại sẽ vô hiệu hóa liên kết trước đó.</li>
      </ul>
      <div class="mt-8 flex flex-col gap-3">
        <button class="btn-secondary btn-block" :disabled="cooldown > 0 || loading" @click="onSubmit">
          <AppIcon name="refresh" :size="16" />
          <span class="num">{{ cooldown > 0 ? `Gửi lại sau ${cooldown}s` : 'Gửi lại email' }}</span>
        </button>
        <button class="btn-ghost btn-block" @click="sentTo = null">Dùng email khác</button>
      </div>
      <FormAlert v-if="serverError" class="mt-4">{{ serverError }}</FormAlert>
    </template>
  </div>
</template>
