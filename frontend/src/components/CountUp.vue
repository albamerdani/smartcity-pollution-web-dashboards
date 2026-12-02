<template><span class="num">{{ display }}</span></template>

<script setup>
/* Animated number (ease-out) — re-animates whenever `value` changes. */
import { ref, watch, onMounted } from 'vue'
import { lang } from '@/i18n'

const props = defineProps({ value: { type: Number, default: null }, decimals: { type: Number, default: 0 }, duration: { type: Number, default: 1100 } })
const display = ref('–')
let current = 0
let raf = null

function render(v) {
  if (v == null) { display.value = '–'; return }
  // Albanian: 1.234,5 · English: 1,234.5 (no reliance on browser locale data)
  const [int, frac] = Math.abs(Number(v)).toFixed(props.decimals).split('.')
  const en = lang.value === 'en'
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, en ? ',' : '.')
  display.value = (Number(v) < 0 ? '−' : '') + grouped + (frac ? (en ? '.' : ',') + frac : '')
}
function animate(to) {
  if (to == null) { render(null); return }
  cancelAnimationFrame(raf)
  const from = current, start = performance.now()
  const step = (now) => {
    const p = Math.min(1, (now - start) / props.duration)
    const e = 1 - Math.pow(1 - p, 3)
    current = from + (to - from) * e
    render(current)
    if (p < 1) raf = requestAnimationFrame(step)
  }
  raf = requestAnimationFrame(step)
}
onMounted(() => animate(props.value))
watch(() => props.value, animate)
watch(lang, () => render(current))
</script>
