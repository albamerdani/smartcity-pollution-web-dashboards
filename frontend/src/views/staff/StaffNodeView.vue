<template>
  <div v-if="d">
    <RouterLink to="/staff/nodes" class="small"><AppIcon icon="solar:arrow-left-linear" :width="14" /> {{ t('st_nodes') }}</RouterLink>
    <div class="row wrapx head">
      <div>
        <h1 class="h-page" style="font-size: 26px">{{ tl(d.node.label) }}</h1>
        <p class="small muted mono">{{ d.node.name }} · {{ d.node.node_type }} · {{ d.node.communication_type }} · {{ d.node.microcontroller_model || '' }}</p>
      </div>
      <div class="spacer"></div>
      <span class="lvl" :style="{ background: statusColor(h.status) }">{{ t('status_' + h.status) }}</span>
      <LiveBadge />
    </div>

    <div class="grid g4 stagger">
      <div class="card card-pad"><p class="label">{{ t('st_last_seen') }}</p><b class="big">{{ h.age_seconds != null ? fmtAge(h.age_seconds) : '–' }}</b><p class="small muted">{{ fmtDateTime(h.last_seen) }}</p></div>
      <div class="card card-pad"><p class="label">{{ t('st_completeness') }}</p><b class="big num">{{ pct(h.completeness) }}</b>
        <div class="bar" style="margin-top: 8px"><i :style="{ width: pct(h.completeness) }"></i></div></div>
      <div class="card card-pad"><p class="label">{{ t('st_failed_payloads') }}</p><b class="big num" :style="{ color: h.failed_payloads ? 'var(--red-500)' : '' }">{{ h.failed_payloads }}</b><p class="small muted">{{ h.warning_payloads }} ⚠ 24 h</p></div>
      <div class="card card-pad"><p class="label">{{ t('st_script') }}</p><b class="big mono" style="font-size: 20px">{{ d.node.script_version || '–' }}</b><p class="small muted">{{ t('interval') }} {{ d.node.interval_seconds }} s</p></div>
    </div>

    <div class="grid g2" style="margin-top: 18px">
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('st_hourly') }}</h3>
        <ChartCanvas type="bar" :data="hourly" :options="{ plugins: { legend: { display: false } }, scales: { x: { ticks: { maxTicksLimit: 8 } } } }" :height="220" />
      </div>
      <div class="card card-pad">
        <div class="row"><h3 class="sec-title">24 h</h3><div class="spacer"></div>
          <select class="sel" v-model="param"><option v-for="p in cfg.publicParams" :key="p.key" :value="p.key">{{ tl(p.label) }}</option></select></div>
        <ChartCanvas v-if="series" :data="series" :options="{ elements: { point: { radius: 0 } }, plugins: { legend: { display: false } } }" :height="220" />
      </div>
    </div>

    <div class="grid g2" style="margin-top: 18px">
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('st_raw') }}</h3>
        <div class="raw" v-if="d.latest_raw">
          <div v-for="(v, k) in rawShown" :key="k" class="raw-i"><span>{{ k }}</span><b class="num mono">{{ v ?? '–' }}</b></div>
        </div>
        <h3 class="sec-title" style="margin-top: 18px">{{ t('st_null_rate') }}</h3>
        <div v-for="(v, k) in h.null_rate" :key="k" class="row nr">
          <span class="small" style="width: 110px">{{ tl(cfg.param(k)?.label) }}</span>
          <div class="bar" style="flex: 1"><i :style="{ width: pct(v), background: v > 0.3 ? 'var(--lvl-red)' : v > 0.05 ? 'var(--lvl-yellow)' : 'var(--lvl-green)' }"></i></div>
          <span class="num small" style="width: 44px; text-align: right">{{ pct(v) }}</span>
        </div>
      </div>
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('st_events') }}</h3>
        <div class="tbl-wrap" style="max-height: 430px; overflow-y: auto">
          <table class="tbl">
            <thead><tr><th>{{ t('when') }}</th><th>Source</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="e in d.recent_events" :key="e.id">
                <td class="small num">{{ fmtDateTime(e.ingested_at) }}</td>
                <td class="small">{{ e.source_type }}</td>
                <td><span class="st" :class="e.parse_status">{{ e.parse_status }}</span>
                  <p v-if="e.parse_error" class="small muted" style="margin-top: 4px; max-width: 280px">{{ e.parse_error }}</p></td>
              </tr>
            </tbody>
          </table>
          <p v-if="!d.recent_events.length" class="small muted" style="padding: 10px 0">–</p>
        </div>
      </div>
    </div>
  </div>
  <div v-else class="skeleton" style="height: 420px"></div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import ChartCanvas from '@/components/charts/ChartCanvas.vue'
import LiveBadge from '@/components/LiveBadge.vue'
import { useConfigStore } from '@/stores/config'
import { useLiveStore } from '@/stores/live'
import { t, tl } from '@/i18n'
import { fmtAge, fmtDateTime, fmtTime, pct } from '@/utils/format'

const props = defineProps({ name: { type: String, required: true } })
const cfg = useConfigStore()
const live = useLiveStore()
const d = ref(null)
const param = ref('pm25')
const series = ref(null)
const h = computed(() => d.value?.health || {})
const statusColor = (s) => ({ online: '#22A65A', delayed: '#E8C031', offline: '#D0342C' }[s] || '#9AA3A0')
const RAW_KEYS = ['measured_at', 'temperature_c', 'humidity_pct', 'bmp_temperature_c', 'pressure_hpa', 'pm25_ug_m3', 'pm10_ug_m3',
  'uv_raw', 'uv_voltage', 'uv_index_estimate', 'uv_digital_state', 'rain_raw', 'rain_voltage', 'rain_digital_state', 'sound_raw', 'sound_voltage', 'sound_index', 'rssi', 'snr']
const rawShown = computed(() => Object.fromEntries(RAW_KEYS.filter((k) => k in (d.value?.latest_raw || {})).map((k) => [k, k === 'measured_at' ? fmtDateTime(d.value.latest_raw[k]) : d.value.latest_raw[k]])))
const hourly = computed(() => ({
  labels: (d.value?.hourly_counts_7d || []).map((x) => fmtDateTime(x.t)),
  datasets: [{ data: (d.value?.hourly_counts_7d || []).map((x) => x.n), backgroundColor: '#5CCB98', borderRadius: 3 }],
}))

async function load() { d.value = await api.staffNode(props.name) }
async function loadSeries() {
  const r = await api.timeseries({ node: props.name, param: param.value, period: '24h' }).catch(() => null)
  const color = cfg.param(param.value)?.color || '#138760'
  series.value = r ? { labels: r.points.map((p) => fmtTime(p.t)), datasets: [{ data: r.points.map((p) => p.v), borderColor: color, backgroundColor: color + '22', fill: true, tension: 0.35, borderWidth: 2 }] } : null
}
watch(param, loadSeries)
let off, debounce
onMounted(() => {
  load(); loadSeries()
  off = live.onEvent((type, data) => {
    if (type === 'measurement' && data.node === props.name) { clearTimeout(debounce); debounce = setTimeout(() => { load(); loadSeries() }, 2000) }
  })
})
onUnmounted(() => { off?.(); clearTimeout(debounce) })
</script>

<style scoped>
.head { margin: 8px 0 18px; align-items: flex-end; }
.big { font-family: var(--font-display); font-size: 26px; font-weight: 600; display: block; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.raw { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 16px; margin-top: 10px; }
.raw-i { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; padding: 5px 0; border-bottom: 1px dashed var(--border-subtle); }
.raw-i span { color: var(--text-tertiary); }
.nr { padding: 4px 0; }
.st { display: inline-flex; height: 22px; align-items: center; padding: 0 9px; border-radius: 100px; font-size: 10.5px; font-weight: 700; background: var(--green-100); color: var(--green-700); }
.st.failed { background: var(--red-100); color: var(--red-500); }
.st.parsed_with_warnings { background: var(--amber-100); color: #9A5B00; }
</style>
