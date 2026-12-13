<!-- Card người nhận báo khẩn cấp khi nghi gục xuống bàn: email và thông báo đẩy ntfy. -->
<script setup lang="ts">
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import SettingRow from '@/components/ui/SettingRow.vue'
import { useMonitorSettingsStore } from '@/stores/monitorSettings'

const store = useMonitorSettingsStore()

// Tạo topic ntfy ngẫu nhiên để người lạ khó đoán.
function randomTopic(): void {
  if (!store.form) return
  const bytes = crypto.getRandomValues(new Uint8Array(8))
  store.form.sos_ntfy_topic = 'postureai-' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}
</script>

<template>
  <InsightCard v-if="store.form && store.full" title="Báo khẩn cấp">
    <template #actions>
      <button class="btn-ghost h-8 text-[13px]" @click="store.sosTest()"><AppIcon name="bell" :size="14" /> Gửi tin kiểm tra</button>
    </template>
    <div class="divide-y divide-line">
      <SettingRow
        label="Email"
        :help="store.full.email_enabled ? 'Gửi email khi gục quá thời gian đã đặt' : 'Máy chủ chưa cấu hình SMTP nên email chỉ ghi vào log'"
        for-id="sos-email"
        stacked
      >
        <input id="sos-email" v-model="store.form.sos_email" type="email" class="input h-9 text-sm" placeholder="nguoithan@example.com" />
      </SettingRow>
      <SettingRow
        label="Thông báo đẩy qua ntfy"
        :help="`Cài app ntfy, bấm dấu cộng rồi nhập đúng topic này trên máy chủ ${store.full.ntfy_server}. Ai biết topic đều đọc được nên hãy dùng chuỗi ngẫu nhiên`"
        for-id="sos-ntfy"
        stacked
      >
        <input
          id="sos-ntfy"
          v-model="store.form.sos_ntfy_topic"
          type="text"
          class="input num h-9 text-sm"
          placeholder="postureai-"
          pattern="[A-Za-z0-9_\-]{6,64}"
          autocomplete="off"
          spellcheck="false"
        />
        <button type="button" class="btn-secondary h-9 shrink-0 text-[13px]" @click="randomTopic">Tạo ngẫu nhiên</button>
      </SettingRow>
    </div>
  </InsightCard>
</template>
