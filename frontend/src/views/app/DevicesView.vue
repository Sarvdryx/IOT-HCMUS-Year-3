<script setup lang="ts">
import { ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import WifiSetup from '@/components/iot/WifiSetup.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import BentoCell from '@/components/ui/BentoCell.vue'
import PageHeader from '@/components/ui/PageHeader.vue'
import SkeletonBlock from '@/components/ui/SkeletonBlock.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { useToastStore } from '@/stores/toast'
import { timeAgo } from '@/utils/format'

const { data, run } = useAsync(iotApi.myDevices)
const toast = useToastStore()
const busy = ref('')

async function claim(id: string): Promise<void> {
  busy.value = id
  try {
    await iotApi.claimDevice(id)
    toast.success('Đã gắn thiết bị vào tài khoản. Hãy hiệu chỉnh tư thế chuẩn trong Cài đặt giám sát.')
    await run()
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    busy.value = ''
  }
}
async function release(id: string): Promise<void> {
  if (!window.confirm('Gỡ thiết bị khỏi tài khoản? Dữ liệu đã lưu vẫn giữ, thiết bị sẽ không ghi thêm cho bạn.')) return
  busy.value = id
  try {
    await iotApi.releaseDevice(id)
    toast.info('Đã gỡ thiết bị.')
    await run()
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    busy.value = ''
  }
}
async function rename(id: string, current: string): Promise<void> {
  const name = window.prompt('Tên thiết bị', current)?.trim()
  if (!name || name === current) return
  try {
    await iotApi.renameDevice(id, name)
    await run()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

const HARDWARE = [
  { icon: 'camera', name: 'ESP32-CAM', role: 'Vi điều khiển + camera + Wi-Fi' },
  { icon: 'target', name: 'Pan-Tilt + 2× SG90', role: 'Xoay camera ngang / dọc' },
  { icon: 'ruler', name: 'Cảm biến siêu âm', role: 'Đo khoảng cách tới màn hình' },
  { icon: 'bulb', name: 'LED RGB', role: 'Xanh / Đỏ / Vàng' },
  { icon: 'volume', name: 'Còi chíp (buzzer)', role: 'Nhắc nhở bằng âm thanh' },
  { icon: 'cpu', name: 'Arduino UNO', role: 'Chỉ dùng để nạp firmware' },
]
const SENSOR_LABEL: Record<string, string> = {
  ultrasonic: 'Cảm biến siêu âm',
  camera: 'Camera',
  led: 'LED RGB',
  buzzer: 'Còi chíp',
}
const STEPS = [
  'Bật thiết bị (ESP32-CAM, hoặc webcam qua camera bridge) và edge AI worker trên máy chủ.',
  'Thiết bị tự xuất hiện ở trang này với nhãn "Chưa có chủ" ngay khi worker gửi dữ liệu.',
  'Bấm "Gắn vào tài khoản của tôi": từ lúc đó dữ liệu, cảnh báo và cài đặt thuộc về tài khoản này.',
  'Vào Cài đặt giám sát → Hiệu chỉnh ngay, ngồi thẳng 5 giây.',
]
</script>

<template>
  <div class="space-y-10">
    <PageHeader eyebrow="Phần cứng" title="Thiết bị của tôi" description="Thiết bị ESP32-CAM đã ghép nối với tài khoản và trạng thái từng linh kiện.">
    </PageHeader>

    <WifiSetup />
    <SkeletonBlock v-if="!data" height="12rem" />
    <p v-else-if="data.length === 0" class="text-sm text-muted">Chưa thấy thiết bị nào. Bật camera và edge AI worker, thiết bị sẽ xuất hiện ở đây sau vài giây.</p>
    <section v-for="d in data ?? []" :key="d.id" class="bento grid-cols-1 xl:grid-cols-3">
      <BentoCell :eyebrow="d.id" :title="d.name">
        <div class="space-y-5">
          <div class="flex flex-wrap items-center gap-3">
            <StatusBadge :kind="d.status" />
            <span v-if="d.claimable" class="text-xs font-medium text-alert">Chưa có chủ</span>
          </div>
          <dl class="grid grid-cols-2 gap-y-2.5 text-[13px]">
            <dt class="text-muted">Địa chỉ IP</dt><dd class="num text-right">{{ d.ip ?? '—' }}</dd>
            <dt class="text-muted">Tín hiệu Wi-Fi</dt><dd class="num text-right">{{ d.rssi_dbm ?? '—' }} dBm</dd>
            <dt class="text-muted">Firmware</dt><dd class="text-right">{{ d.firmware }}</dd>
            <dt class="text-muted">Camera</dt><dd class="num text-right">{{ d.camera.resolution }}</dd>
            <dt class="text-muted">Lần cuối</dt><dd class="text-right">{{ timeAgo(d.last_seen) }}</dd>
          </dl>
          <div class="flex flex-wrap gap-3">
            <button v-if="d.claimable" class="btn-primary" :disabled="busy === d.id" @click="claim(d.id)">Gắn vào tài khoản của tôi</button>
            <template v-if="d.owned_by_me">
              <button class="btn-secondary" @click="rename(d.id, d.name)">Đổi tên</button>
              <button class="btn-ghost hover:text-alert" :disabled="busy === d.id" @click="release(d.id)">Gỡ khỏi tài khoản</button>
            </template>
          </div>
        </div>
      </BentoCell>
      <BentoCell eyebrow="Linh kiện" title="Tình trạng cảm biến">
        <ul class="space-y-3 text-sm">
          <li v-for="(ok, key) in d.sensors" :key="key" class="flex items-center justify-between">
            <span class="text-ink">{{ SENSOR_LABEL[key] ?? key }}</span>
            <span class="flex items-center gap-1.5 text-xs" :class="ok ? 'text-safe' : 'text-muted'"><AppIcon :name="ok ? 'check' : 'x'" :size="14" />{{ ok ? 'Có dữ liệu' : 'Chưa kết nối' }}</span>
          </li>
        </ul>
        <div class="mt-6 border-t border-line pt-6"><LedIndicator :color="d.led" /></div>
      </BentoCell>
      <BentoCell eyebrow="Góc camera" title="Servo Pan / Tilt">
        <div class="grid grid-cols-2 gap-px border border-line bg-line">
          <div class="bg-surface p-5"><p class="eyebrow">Pan</p><p class="num mt-2 text-2xl font-semibold">{{ d.servo.pan_deg }}°</p></div>
          <div class="bg-surface p-5"><p class="eyebrow">Tilt</p><p class="num mt-2 text-2xl font-semibold">{{ d.servo.tilt_deg }}°</p></div>
        </div>
        <RouterLink :to="{ name: 'live' }" class="btn-secondary mt-6">Điều chỉnh trong Giám sát trực tiếp</RouterLink>
      </BentoCell>
    </section>

    <section class="bento grid-cols-1 xl:grid-cols-2">
      <BentoCell eyebrow="Bộ linh kiện" title="Danh sách phần cứng">
        <ul class="divide-y divide-line">
          <li v-for="h in HARDWARE" :key="h.name" class="flex items-center gap-4 py-3 first:pt-0 last:pb-0">
            <AppIcon :name="h.icon" :size="18" class="shrink-0 text-muted" />
            <span class="flex-1 text-sm font-medium text-ink">{{ h.name }}</span>
            <span class="text-[13px] text-muted">{{ h.role }}</span>
          </li>
        </ul>
      </BentoCell>
      <BentoCell eyebrow="Thêm thiết bị" title="Gắn thiết bị vào tài khoản">
        <ol class="space-y-4">
          <li v-for="(s, i) in STEPS" :key="i" class="flex gap-4 text-sm leading-relaxed">
            <span class="num grid size-6 shrink-0 place-items-center rounded-md border border-line text-xs font-semibold">{{ i + 1 }}</span>
            <span class="text-muted">{{ s }}</span>
          </li>
        </ol>
      </BentoCell>
    </section>
  </div>
</template>
