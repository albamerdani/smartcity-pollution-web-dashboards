<template>
  <div class="chart-box" :style="{ height: height + 'px' }"><canvas ref="el"></canvas></div>
</template>

<script setup>
/* Minimal Chart.js 4 wrapper: rebuilds data on change, animates updates. */
import { onBeforeUnmount, onMounted, ref, watch, markRaw } from 'vue'
import {
  Chart, LineController, BarController, LineElement, BarElement, PointElement, CategoryScale, LinearScale,
  Filler, Tooltip, Legend,
} from 'chart.js'

Chart.register(LineController, BarController, LineElement, BarElement, PointElement, CategoryScale, LinearScale, Filler, Tooltip, Legend)
Chart.defaults.font.family = 'Inter, system-ui, sans-serif'
Chart.defaults.font.size = 11.5
Chart.defaults.color = '#6E7B75'
Chart.defaults.plugins.tooltip.backgroundColor = '#063B2C'
Chart.defaults.plugins.tooltip.padding = 10
Chart.defaults.plugins.tooltip.cornerRadius = 10
Chart.defaults.plugins.legend.labels.usePointStyle = true
Chart.defaults.plugins.legend.labels.boxWidth = 8

const props = defineProps({
  type: { type: String, default: 'line' },
  data: { type: Object, required: true },
  options: { type: Object, default: () => ({}) },
  height: { type: Number, default: 260 },
})
const el = ref(null)
let chart = null

const base = () => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  animation: { duration: 900, easing: 'easeOutQuart' },
  scales: {
    x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 18 } },
    y: { grid: { color: 'rgba(6,59,44,.06)' }, border: { display: false } },
  },
  plugins: { legend: { position: 'bottom' } },
})

function merge(a, b) {
  const out = { ...a }
  for (const k in b) out[k] = b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) ? merge(a[k] || {}, b[k]) : b[k]
  return out
}

onMounted(() => {
  chart = markRaw(new Chart(el.value, { type: props.type, data: props.data, options: merge(base(), props.options) }))
})
watch(() => props.data, (d) => { if (chart) { chart.data = d; chart.update() } }, { deep: false })
watch(() => props.options, (o) => { if (chart) { chart.options = merge(base(), o); chart.update() } })
onBeforeUnmount(() => { chart?.destroy(); chart = null })
</script>

<style scoped>
.chart-box { position: relative; width: 100%; }
</style>
