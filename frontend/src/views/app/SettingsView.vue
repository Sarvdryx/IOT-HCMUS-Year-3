<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { getErrorMessage } from '@/api/errors'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import FormAlert from '@/components/ui/FormAlert.vue'
import FormField from '@/components/ui/FormField.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import PasswordStrength from '@/components/ui/PasswordStrength.vue'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import { fmtDate } from '@/utils/format'
import { passwordError } from '@/utils/validation'

const auth = useAuthStore()
const toast = useToastStore()

// ---------- Profile ----------
const fullName = ref(auth.user?.full_name ?? '')
const savingProfile = ref(false)
const profileDirty = computed(() => (fullName.value.trim() || null) !== (auth.user?.full_name ?? null))
async function saveProfile(): Promise<void> {
  if (fullName.value.length > 255) return toast.error('Họ tên tối đa 255 ký tự.')
  savingProfile.value = true
  try {
    await auth.updateProfile(fullName.value.trim() || null)
    toast.success('Đã lưu hồ sơ.')
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    savingProfile.value = false
  }
}

// ---------- Password ----------
const pw = reactive({ current: '', next: '', confirm: '' })
const pwErr = reactive<{ current: string | null; next: string | null; confirm: string | null }>({ current: null, next: null, confirm: null })
const pwServerError = ref<string | null>(null)
const pwDone = ref(false)
const savingPw = ref(false)
const shakeKey = ref(0)

function validatePw(): boolean {
  pwErr.current = pw.current ? null : 'Nhập mật khẩu hiện tại'
  pwErr.next = passwordError(pw.next) ?? (pw.next === pw.current ? 'Mật khẩu mới phải khác mật khẩu hiện tại' : null)
  pwErr.confirm = pw.confirm === pw.next ? null : 'Mật khẩu xác nhận không khớp'
  return !pwErr.current && !pwErr.next && !pwErr.confirm
}

async function changePassword(): Promise<void> {
  pwServerError.value = null
  pwDone.value = false
  if (!validatePw()) return
  savingPw.value = true
  try {
    await auth.changePassword(pw.current, pw.next)
    pw.current = pw.next = pw.confirm = ''
    pwDone.value = true
    toast.success('Đã đổi mật khẩu.')
  } catch (err) {
    const msg = getErrorMessage(err)
    if (/hiện tại không đúng/.test(msg)) pwErr.current = msg
    else pwServerError.value = msg
    shakeKey.value++
  } finally {
    savingPw.value = false
  }
}

const lastChanged = computed(() => (auth.user?.password_changed_at ? fmtDate(auth.user.password_changed_at) : 'Chưa đổi lần nào'))
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Tài khoản" title="Hồ sơ & bảo mật" description="Thông tin tài khoản và mật khẩu đăng nhập." />

    <section class="bento grid-cols-1 xl:grid-cols-2">
      <BentoCell eyebrow="Tài khoản" title="Thông tin tài khoản">
        <dl class="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
          <div><dt class="eyebrow">Tên đăng nhập</dt><dd class="mt-1 text-ink">@{{ auth.user?.username }}</dd></div>
          <div><dt class="eyebrow">Ngày tạo</dt><dd class="num mt-1 text-ink">{{ auth.user ? fmtDate(auth.user.created_at) : '—' }}</dd></div>
          <div class="sm:col-span-2"><dt class="eyebrow">Email</dt><dd class="mt-1 break-all text-ink">{{ auth.user?.email }}</dd></div>
        </dl>
        <p class="mt-4 text-xs leading-relaxed text-muted">Tên đăng nhập và email dùng để đăng nhập, nhận link đặt lại mật khẩu nên không đổi được.</p>

        <form class="mt-8 max-w-md space-y-5 border-t border-line pt-8" @submit.prevent="saveProfile">
          <FormField v-model="fullName" label="Họ và tên" placeholder="Nguyễn Văn A" autocomplete="name" hint="Hiện trên thanh bên và trong email báo khẩn cấp." />
          <button type="submit" class="btn-primary" :disabled="!profileDirty || savingProfile">
            <AppIcon v-if="savingProfile" name="spinner" :size="16" /> Lưu họ tên
          </button>
        </form>
      </BentoCell>

      <BentoCell eyebrow="Bảo mật" title="Mật khẩu">
        <p class="text-sm text-muted">Lần đổi gần nhất: <span class="num text-ink">{{ lastChanged }}</span></p>

        <form class="mt-6 max-w-md space-y-5" novalidate @submit.prevent="changePassword">
          <FormAlert v-if="pwDone" kind="success">Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất.</FormAlert>
          <FormAlert v-if="pwServerError" :key="shakeKey">{{ pwServerError }}</FormAlert>
          <!-- hidden username helps password managers update the right entry -->
          <input type="text" name="username" autocomplete="username" :value="auth.user?.username" class="hidden" readonly />
          <FormField v-model="pw.current" label="Mật khẩu hiện tại" type="password" autocomplete="current-password" :error="pwErr.current" required />
          <FormField v-model="pw.next" label="Mật khẩu mới" type="password" autocomplete="new-password" :error="pwErr.next" required>
            <PasswordStrength :password="pw.next" />
          </FormField>
          <FormField v-model="pw.confirm" label="Xác nhận mật khẩu mới" type="password" autocomplete="new-password" :error="pwErr.confirm" required />
          <button type="submit" class="btn-primary" :disabled="savingPw">
            <AppIcon v-if="savingPw" name="spinner" :size="16" /> {{ savingPw ? 'Đang đổi…' : 'Đổi mật khẩu' }}
          </button>
        </form>

        <ul class="mt-8 space-y-2 border-t border-line pt-6 text-[13px] leading-relaxed text-muted">
          <li>· Đổi mật khẩu sẽ <span class="text-ink">đăng xuất mọi thiết bị khác</span>; phiên hiện tại vẫn giữ.</li>
          <li>· Bạn sẽ nhận email thông báo sau khi đổi.</li>
          <li>
            · Quên mật khẩu hiện tại?
            <RouterLink :to="{ name: 'forgot-password', query: { email: auth.user?.email } }" class="text-ink underline underline-offset-4">Đặt lại qua email</RouterLink>
          </li>
        </ul>
      </BentoCell>
    </section>
  </div>
</template>
