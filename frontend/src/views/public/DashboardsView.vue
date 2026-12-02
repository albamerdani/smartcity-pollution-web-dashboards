<template>
  <div class="wrap page">
    <span class="eyebrow"><AppIcon icon="solar:chart-2-linear" :width="14" />{{ t('nav_dash') }}</span>
    <h1 class="h-page">{{ t('dash_title') }}</h1>
    <p class="lede">{{ t('dash_sub') }}</p>

    <div class="card controls fade-in">
      <div>
        <span class="label">{{ t('param') }}</span>
        <div class="row wrapx" style="gap: 6px">
          <button v-for="p in cfg.publicParams" :key="p.key" class="chip" :class="{ on: param === p.key }" @click="param = p.key">
            <i :style="{ background: p.color }"></i>{{ tl(p.label) }}
          </button>
        </div>
      </div>
      <div>
        <span class="label">{{ t('period') }}</span>
        <div class="seg">
          <button v-for="p in periods" :key="p" :class="{ on: period === p }" @click="period = p">{{ t('p_' + p) }}</button>
        </div>
      </div>
    </div>

    <div class="grid g3 stagger" style="margin-bottom: 18px">
      <div v-for="c in summaries" :key="c.key" class="card card-pad kpi lift">
        <div class="row"><b>{{ tl(c.name) }}</b><div class="spacer"></div><LevelBadge :param="param" :value="c.summary?.avg" /></div>
        <div class="kpi-v num"><CountUp :value="c.summary?.avg" :decimals="cfg.param(param)?.decimals ?? 1" /><small>{{ cfg.param(param)?.unit }}</small></div>
        <div class="row small muted num">
          <span>{{ t('min') }} {{ cfg.fmt(param, c.summary?.min) }}</span>·<span>{{ t('max') }} {{ cfg.fmt(param, c.summary?.max) }}</span>
          <span class="spacer"></span>
          <span v-if="c.summary?.delta != null" :class="['delta', c.summary.delta > 0 ? 'up' : 'down']">
            <AppIcon :icon="c.summary.delta > 0 ? 'solar:arrow-right-up-linear' : 'solar:arrow-right-down-linear'" :width="13" />{{ cfg.fmt(param, Math.abs(c.summary.delta)) }}
          </span>
        </div>
      </div>
    </div>

    <div class="card card-pad">
      <h3 class="sec-title">{{ t('trend_t') }} · {{ tl(cfg.param(param)?.label) }}</h3>
      <p class="sec-sub">{{ t('node_series') }}</p>
      <StateBlock :loading="!trend" :height="300"><ChartCanvas :data="trend" :options="lineOpts" :height="300" /></StateBlock>
    </div>

    <div class="grid g2" style="margin-top: 18px">
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('daily_node_t') }}</h3>
        <p class="sec-sub">{{ t('p_30d') }}</p>
        <StateBlock :loading="!daily" :height="260"><ChartCanvas type="bar" :data="daily" :options="barOpts" :height="260" /></StateBlock>
      </div>
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('diurnal_t') }}</h3>
        <p class="sec-sub">{{ t('diurnal_sub') }}</p>
        <StateBlock :loading="!diurnal" :height="260"><ChartCanvas :data="diurnal" :options="lineOpts" :height="260" /></StateBlock>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 18px" v-if="exc">
      <h3 class="sec-title">{{ t('exc_t') }} · PM2.5</h3>
      <p class="sec-sub">{{ t('exc_sub', { limit: exc.limit }) }}</p>
      <div class="exc">
        <div v-for="c in cfg.cities" :key="c.key" class="exc-row">
          <div class="exc-city"><b>{{ tl(c.name) }}</b><span class="small muted">{{ pct(exc.cities[c.key]?.share) }} {{ t('exc_share') }}</span></div>
          <div class="cells">
            <i v-for="(v, i) in exc.cities[c.key]?.exceeded_hours" :key="i" :title="`${exc.days[i]}: ${v ?? '–'} h`"
               :style="{ background: excColor(v), animationDelay: i * 18 + 'ms' }"></i>
          </div>
        </div>
        <div class="row small muted" style="justify-content: flex-end; gap: 12px; margin-top: 6px">
          <span v-for="s in excScale" :key="s.l" class="row" style="gap: 5px"><i class="sq" :style="{ background: s.c }"></i>{{ s.l }}</span>
        </div>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 18px">
      <h3 class="sec-title">{{ t('nodes_table') }}</h3>
      <div class="tbl-wrap" style="margin-top: 10px">
        <table class="tbl">
          <thead><tr><th>{{ t('node') }}</th><th>{{ t('city') }}</th><th>{{ t('last_reading') }}</th>
            <th v-for="p in tableParams" :key="p.key">{{ tl(p.label) }}</th></tr></thead>
          <tbody>
            <tr v-for="n in nodes" :key="n.name" class="click" @click="router.push({ path: '/map', query: { city: n.city } })">
              <td><span class="row" style="gap: 8px"><i class="dot" :class="{ live: n.status === 'online' }" :style="{ background: statusColor(n.status) }"></i><b>{{ tl(n.label) }}</b></span></td>
              <td>{{ tl(cfg.city(n.city)?.name) }}</td>
              <td class="muted num">{{ n.age_seconds != null ? fmtAge(n.age_seconds) + ' ' + t('ago') : '–' }}</td>
              <td v-for="p in tableParams" :key="p.key" class="num"><span class="cell-v" :style="{ color: n.levels?.[p.key]?.color }">{{ cfg.fmt(p.key, n.values?.[p.key]) }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import ChartCanvas from '@/components/charts/ChartCanvas.vue'
import CountUp from '@/components/CountUp.vue'
import LevelBadge from '@/components/LevelBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useConfigStore } from '@/stores/config'
import { useLiveStore } from '@/stores/live'
import { lang, t, tl } from '@/i18n'
import { fmtAge, fmtDate, fmtDateTime, fmtTime, pct } from '@/utils/format'

const cfg = useConfigStore()
const live = useLiveStore()
const router = useRouter()
// Two nodes per city: the city's colour and a clearly different second shade of it
const NODE_SHADES = {
  tirana: ['#138760', '#7CC96A'], elbasan: ['#E8772E', '#A83E12'], korca: ['#3B82F6', '#1E3A8A'],
}
const OTHER_SHADES = ['#8B5CF6', '#D0342C', '#0EA5A4', '#9AA3A0']
const periods = ['24h', '3d', '7d', '30d']
const param = ref('pm25')
const period = ref('24h')
const trend = ref(null)
const summaries = ref([])
const daily = ref(null)
const diurnal = ref(null)
const exc = ref(null)
const nodes = ref([])
const tableParams = computed(() => cfg.publicParams.slice(0, 6))
const excScale = [{ c: '#E5F7EE', l: '0 h' }, { c: '#E8C031', l: '1–4 h' }, { c: '#E8772E', l: '5–12 h' }, { c: '#D0342C', l: '> 12 h' }]

const lineOpts = computed(() => ({ elements: { point: { radius: 0, hoverRadius: 4 } }, scales: { y: { title: { display: true, text: cfg.param(param.value)?.unit } } } }))
const barOpts = { borderRadius: 5, scales: { x: { ticks: { maxTicksLimit: 10 } } } }

function statusColor(s) { return { online: '#22A65A', delayed: '#E8C031', offline: '#D0342C' }[s] || '#9AA3A0' }
function excColor(v) { if (v == null) return '#F0F5F2'; if (v === 0) return '#E5F7EE'; if (v <= 4) return '#E8C031'; if (v <= 12) return '#E8772E'; return '#D0342C' }
/* node -> colour: nth node of a city gets the nth shade of that city's colour */
function nodeColors(list) {
  const seen = {}
  const out = {}
  list.forEach((n, i) => {
    const k = seen[n.city] = (seen[n.city] ?? -1) + 1
    const shades = NODE_SHADES[n.city]
    out[n.name] = shades ? shades[k % shades.length] : OTHER_SHADES[i % OTHER_SHADES.length]
  })
  return out
}
const nodeLabel = (n) => tl(n.label) || n.name
const nds = (n, color, data, extra = {}) => ({ label: nodeLabel(n), data, borderColor: color, backgroundColor: color + '33', borderWidth: 2.2, tension: 0.35, fill: false, spanGaps: true, ...extra })

async function loadTrend() {
  trend.value = null
  const [res, byNode] = await Promise.all([
    Promise.all(cfg.cities.map((c) => api.timeseries({ param: param.value, city: c.key, period: period.value }).catch(() => null))),
    api.timeseriesNodes({ param: param.value, period: period.value }).catch(() => null),
  ])
  summaries.value = cfg.cities.map((c, i) => ({ ...c, summary: res[i]?.summary }))
  const list = byNode?.node_list || []
  const colors = nodeColors(list)
  const labels = new Set()
  list.forEach((n) => (byNode.nodes[n.name] || []).forEach((p) => labels.add(p.t)))
  const sorted = [...labels].sort()
  const fmtL = period.value === '24h' ? fmtTime : period.value === '30d' ? fmtDate : fmtDateTime
  trend.value = {
    labels: sorted.map(fmtL),
    datasets: list.map((n) => {
      const map = new Map((byNode.nodes[n.name] || []).map((p) => [p.t, p.v]))
      return nds(n, colors[n.name], sorted.map((tk) => map.get(tk) ?? null))
    }),
  }
}
async function loadAggregates() {
  daily.value = diurnal.value = null
  const [d, h] = await Promise.all([api.daily(param.value, 30), api.diurnal(param.value, 14)])
  const dc = nodeColors(d.node_list || [])
  const hc = nodeColors(h.node_list || [])
  daily.value = { labels: d.days.map((x) => fmtDate(x + 'T12:00:00')), datasets: (d.node_list || []).map((n) => nds(n, dc[n.name], d.nodes[n.name], { backgroundColor: dc[n.name] })) }
  diurnal.value = { labels: h.hours.map((x) => `${String(x).padStart(2, '0')}:00`), datasets: (h.node_list || []).map((n) => nds(n, hc[n.name], h.nodes[n.name], { fill: true, backgroundColor: hc[n.name] + '14' })) }
}
async function loadStatic() {
  exc.value = await api.exceedances('pm25', 30).catch(() => null)
  nodes.value = (await api.nodes().catch(() => ({ nodes: [] }))).nodes
}

watch([param, period], loadTrend)
watch(param, loadAggregates)
watch(lang, () => { loadTrend(); loadAggregates() })
let off, debounce
onMounted(() => {
  loadTrend(); loadAggregates(); loadStatic()
  off = live.onEvent((type) => {
    if (type !== 'measurement') return
    clearTimeout(debounce)
    debounce = setTimeout(() => { loadStatic(); if (period.value === '24h') loadTrend() }, 5000)
  })
})
onUnmounted(() => { off?.(); clearTimeout(debounce) })
</script>

<style scoped>
.controls { padding: 16px 18px; display: flex; flex-wrap: wrap; gap: 16px 28px; margin: 22px 0 18px; }
.kpi-v { font-family: var(--font-display); font-size: 34px; font-weight: 600; margin: 10px 0 6px; letter-spacing: -.03em; }
.kpi-v small { font-size: 13px; color: var(--text-tertiary); margin-left: 5px; font-weight: 500; }
.delta { display: inline-flex; align-items: center; gap: 2px; font-weight: 700; }
.delta.up { color: var(--lvl-orange); } .delta.down { color: var(--lvl-green); }
.exc { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; }
.exc-row { display: grid; grid-template-columns: 170px 1fr; gap: 16px; align-items: center; }
.exc-city { display: flex; flex-direction: column; }
.cells { display: grid; grid-template-columns: repeat(30, 1fr); gap: 3px; }
.cells i { height: 22px; border-radius: 4px; animation: sc-pop 420ms both; }
.sq { width: 11px; height: 11px; border-radius: 3px; display: inline-block; }
.cell-v { font-weight: 700; }
@media (max-width: 760px) { .exc-row { grid-template-columns: 1fr; } }
</style>
