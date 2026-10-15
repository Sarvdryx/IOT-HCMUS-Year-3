<script setup lang="ts">
/** Decorative animated illustration: a spine with IoT sensor nodes + live posture readout. */
const vertebrae = Array.from({ length: 11 }, (_, i) => ({
  y: 70 + i * 22,
  // gentle natural S-curve of a healthy spine
  x: 160 + Math.sin((i / 10) * Math.PI * 1.6 - 0.4) * 10,
  w: 34 - Math.abs(5 - i) * 1.2,
}))
const sensors = [2, 6, 9]
</script>

<template>
  <div class="relative mx-auto w-full max-w-sm animate-float">
    <svg viewBox="0 0 320 340" class="w-full drop-shadow-2xl" aria-hidden="true">
      <defs>
        <linearGradient id="spineGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#5eead4" />
          <stop offset="1" stop-color="#10b981" />
        </linearGradient>
        <radialGradient id="glow">
          <stop offset="0" stop-color="#2dd4bf" stop-opacity="0.45" />
          <stop offset="1" stop-color="#2dd4bf" stop-opacity="0" />
        </radialGradient>
      </defs>

      <circle cx="160" cy="180" r="150" fill="url(#glow)" />
      <!-- head -->
      <circle cx="160" cy="38" r="22" fill="none" stroke="#99f6e4" stroke-width="3" opacity="0.8" />
      <!-- spinal cord -->
      <polyline
        :points="vertebrae.map((v) => `${v.x},${v.y}`).join(' ')"
        fill="none"
        stroke="#99f6e4"
        stroke-width="2"
        stroke-dasharray="4 5"
        opacity="0.6"
      />
      <!-- vertebrae -->
      <rect
        v-for="(v, i) in vertebrae"
        :key="i"
        :x="v.x - v.w / 2"
        :y="v.y - 7"
        :width="v.w"
        height="14"
        rx="7"
        fill="url(#spineGrad)"
        :opacity="0.55 + i * 0.04"
      />
      <!-- IoT sensors -->
      <g v-for="s in sensors" :key="s">
        <circle :cx="(vertebrae[s]?.x ?? 160) + 48" :cy="vertebrae[s]?.y ?? 0" r="10" fill="#2dd4bf" class="origin-center animate-pulse-ring" style="transform-box: fill-box" />
        <circle :cx="(vertebrae[s]?.x ?? 160) + 48" :cy="vertebrae[s]?.y ?? 0" r="6" fill="#ccfbf1" />
        <line
          :x1="(vertebrae[s]?.x ?? 160) + 20"
          :y1="vertebrae[s]?.y ?? 0"
          :x2="(vertebrae[s]?.x ?? 160) + 42"
          :y2="vertebrae[s]?.y ?? 0"
          stroke="#5eead4"
          stroke-width="1.5"
        />
      </g>
    </svg>

    <!-- floating readout cards -->
    <div class="absolute -left-2 top-16 rounded-2xl border border-white/15 bg-white/10 px-4 py-3 backdrop-blur-md">
      <p class="text-[11px] font-medium uppercase tracking-wider text-teal-100/70">Góc cổ</p>
      <p class="text-xl font-bold text-white">12.4°</p>
      <p class="text-[11px] font-semibold text-emerald-300">● Tư thế tốt</p>
    </div>
    <div class="absolute -right-2 bottom-14 rounded-2xl border border-white/15 bg-white/10 px-4 py-3 backdrop-blur-md">
      <p class="text-[11px] font-medium uppercase tracking-wider text-teal-100/70">Điểm hôm nay</p>
      <p class="text-xl font-bold text-white">92<span class="text-sm text-teal-100/60">/100</span></p>
      <div class="mt-1 h-1.5 w-24 overflow-hidden rounded-full bg-white/15">
        <div class="h-full w-[92%] rounded-full bg-gradient-to-r from-teal-300 to-emerald-400" />
      </div>
    </div>
  </div>
</template>
