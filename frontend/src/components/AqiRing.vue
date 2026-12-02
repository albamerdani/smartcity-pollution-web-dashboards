<template>
  <div class="ring" :style="{ width: size + 'px', height: size + 'px' }">
    <svg :width="size" :height="size" viewBox="0 0 100 100">
      <circle cx="50" cy="50" r="42" stroke="var(--neutral-100)" stroke-width="9" fill="none" />
      <circle cx="50" cy="50" r="42" :stroke="color" stroke-width="9" fill="none" stroke-linecap="round"
              :stroke-dasharray="circ" :stroke-dashoffset="offset" transform="rotate(-90 50 50)" class="arc" />
    </svg>
    <div class="ring-in">
      <b :style="{ color }"><CountUp :value="value" /></b>
      <span class="ring-l">AQI</span>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import CountUp from './CountUp.vue'

const props = defineProps({ value: { type: Number, default: null }, color: { type: String, default: '#9AA3A0' }, size: { type: Number, default: 84 } })
const circ = 2 * Math.PI * 42
const mounted = ref(false)
onMounted(() => requestAnimationFrame(() => { mounted.value = true }))
const offset = computed(() => {
  const frac = props.value == null || !mounted.value ? 0 : Math.min(1, props.value / 200)
  return circ * (1 - frac)
})
</script>

<style scoped>
.ring { position: relative; flex-shrink: 0; }
.arc { transition: stroke-dashoffset 1200ms cubic-bezier(.32,.72,0,1), stroke 400ms; }
.ring-in { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.ring-in b { font-family: var(--font-display); font-size: 22px; font-weight: 700; line-height: 1; }
.ring-in .ring-l { font-size: 9px; font-weight: 700; letter-spacing: .14em; color: var(--text-tertiary); margin-top: 3px; }
</style>
