<script setup lang="ts">
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ToastHost from '@/components/ui/ToastHost.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

// If the session dies mid-use (refresh expired, password changed elsewhere, account disabled) -> login.
watch(
  () => auth.isAuthenticated,
  (isAuth) => {
    if (!isAuth && auth.initialized && route.meta.requiresAuth) {
      if (auth.endedByUser) void router.replace({ name: 'login' })
      else void router.replace({ name: 'login', query: { redirect: route.fullPath, notice: 'session-expired' } })
    }
  },
)
</script>

<template>
  <RouterView v-slot="{ Component }">
    <Transition name="page" mode="out-in">
      <component :is="Component" />
    </Transition>
  </RouterView>
  <ToastHost />
</template>

<style>
.page-enter-active,
.page-leave-active {
  transition: opacity 0.15s ease;
}
.page-enter-from,
.page-leave-to {
  opacity: 0;
}
</style>
