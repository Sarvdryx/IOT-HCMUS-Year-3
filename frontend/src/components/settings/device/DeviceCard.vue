<!-- Card một thiết bị: thông tin, tình trạng cảm biến, góc camera, gắn gỡ và đổi tên. -->
<script setup lang="ts">
import { ref } from 'vue'
import { getErrorMessage } from '@/api/http'
import { iotApi } from '@/api/iot'
import DeviceServoControl from '@/components/iot/DeviceServoControl.vue'
import LedIndicator from '@/components/iot/LedIndicator.vue'
import AppIcon from '@/components/ui/AppIcon.vue'
import InsightCard from '@/components/ui/InsightCard.vue'
import StatusBadge from '@/components/ui/StatusBadge.vue'
import { useToastStore } from '@/stores/toast'
import type { Device } from '@/types/iot'
import { timeAgo } from '@/utils/format'

const props = defineProps<{ device: Device }>()
const emit = defineEmits<{ changed: [] }>()
const toast = useToastStore()
const busy = ref(false)

const SENSOR_LABEL: Record<string, string> = {
  ultrasonic: 'Cảm biến siêu âm',
  camera: 'Camera',
  led: 'LED xanh, vàng, đỏ',
  buzzer: 'Còi chíp',
}

// Chạy một thao tác trên thiết bị, báo lỗi nếu có rồi tải lại danh sách.
async function act(fn: () => Promise<unknown>, done?: string): Promise<void> {
  busy.value = true
  try {
    await fn()
    if (done) toast.success(done)
    emit('changed')
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    busy.value = false
  }
}

// Gắn thiết bị chưa có chủ vào tài khoản đang đăng nhập.
function claim(): void {
  void act(() => iotApi.claimDevice(props.device.id), 'Đã gắn thiết bị. Hãy hiệu chỉnh tư thế chuẩn ở tab Cảnh báo')
}

// Gỡ thiết bị khỏi tài khoản sau khi người dùng xác nhận.
function release(): void {
  if (!window.confirm('Gỡ thiết bị khỏi tài khoản? Dữ liệu đã lưu vẫn giữ, thiết bị sẽ không ghi thêm cho bạn')) return
  void act(() => iotApi.releaseDevice(props.device.id), 'Đã gỡ thiết bị')
}

// Đổi tên thiết bị theo tên người dùng nhập.
function rename(): void {
  const name = window.prompt('Tên thiết bị', props.device.name)?.trim()
  if (name && name !== props.device.name) void act(() => iotApi.renameDevice(props.device.id, name))
}
</script>

<template>
  <InsightCard :title="device.name" :meta="device.id" flush>
    <template #actions>
      <span v-if="device.claimable" class="text-xs font-medium text-alert">Chưa có chủ</span>
      <StatusBadge :kind="device.status" />
    </template>
    <div class="grid divide-y divide-line xl:grid-cols-3 xl:divide-x xl:divide-y-0">
      <section class="p-8">
        <h3 class="eyebrow mb-5">Thông tin</h3>
        <dl class="grid grid-cols-2 gap-y-2.5 text-[13px]">
          <dt class="text-muted">Địa chỉ IP</dt><dd class="num text-right">{{ device.ip ?? 'Chưa rõ' }}</dd>
          <dt class="text-muted">Tín hiệu Wi-Fi</dt><dd class="num text-right">{{ device.rssi_dbm !== null ? `${device.rssi_dbm} dBm` : 'Chưa rõ' }}</dd>
          <dt class="text-muted">Firmware</dt><dd class="text-right">{{ device.firmware }}</dd>
          <dt class="text-muted">Camera</dt><dd class="num text-right">{{ device.camera.resolution }}</dd>
          <dt class="text-muted">Lần cuối</dt><dd class="text-right">{{ timeAgo(device.last_seen) }}</dd>
        </dl>
        <div class="mt-6 flex flex-wrap gap-2">
          <button v-if="device.claimable" class="btn-primary h-9" :disabled="busy" @click="claim">Gắn vào tài khoản của tôi</button>
          <template v-if="device.owned_by_me">
            <button class="btn-secondary h-9" :disabled="busy" @click="rename">Đổi tên</button>
            <button class="btn-ghost hover:text-alert" :disabled="busy" @click="release">Gỡ khỏi tài khoản</button>
          </template>
        </div>
      </section>
      <section class="p-8">
        <h3 class="eyebrow mb-5">Cảm biến</h3>
        <ul class="space-y-3 text-sm">
          <li v-for="(ok, key) in device.sensors" :key="key" class="flex items-center justify-between">
            <span class="text-ink">{{ SENSOR_LABEL[key] ?? key }}</span>
            <span class="flex items-center gap-1.5 text-xs" :class="ok ? 'text-safe' : 'text-muted'">
              <AppIcon :name="ok ? 'check' : 'x'" :size="14" />{{ ok ? 'Có dữ liệu' : 'Chưa kết nối' }}
            </span>
          </li>
        </ul>
        <div class="mt-6 border-t border-line pt-6"><LedIndicator :color="device.led" /></div>
      </section>
      <section class="p-8">
        <h3 class="eyebrow mb-5">Góc camera</h3>
        <DeviceServoControl v-if="device.owned_by_me" :device-id="device.id" />
        <p v-else class="text-sm text-muted">Gắn thiết bị vào tài khoản để điều khiển góc camera</p>
      </section>
    </div>
  </InsightCard>
</template>
