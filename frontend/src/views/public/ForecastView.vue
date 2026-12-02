<template>
  <div class="wrap page">
    <span class="eyebrow"><AppIcon icon="solar:cpu-bolt-linear" :width="14" />Machine learning</span>
    <h1 class="h-page">{{ t('fc_title') }}</h1>
    <p class="lede">{{ t('fc_sub') }}</p>

    <div class="card controls fade-in">
      <div>
        <span class="label">{{ t('city') }} / {{ t('node') }}</span>
        <select class="sel" v-model="scope">
          <optgroup :label="t('city_avg')">
            <option v-for="c in cfg.cities" :key="c.key" :value="'city:' + c.key">{{ tl(c.name) }}</option>
          </optgroup>
          <optgroup :label="t('node')">
            <option v-for="n in nodes" :key="n.name" :value="'node:' + n.name">{{ tl(n.label) }}</option>
          </optgroup>
        </select>
      </div>
      <div>
        <span class="label">{{ t('param') }}</span>
        <div class="row wrapx" style="gap: 6px">
          <button v-for="p in cfg.forecastParams" :key="p.key" class="chip" :class="{ on: param === p.key }" @click="param = p.key">
            <i :style="{ background: p.color }"></i>{{ tl(p.label) }}
          </button>
        </div>
      </div>
    </div>

    <div class="card card-pad">
      <div class="row wrapx">
        <h3 class="sec-title">{{ scopeLabel }} · {{ tl(cfg.param(param)?.label) }}</h3>
        <div class="spacer"></div>
        <template v-if="fc?.points?.length">
          <span class="tag"><AppIcon icon="solar:clock-circle-linear" :width="13" />{{ t('origin') }}: {{ fmtDateTime(fc.origin) }}</span>
          <span class="tag" :class="fc.release_status">{{ t('release_' + fc.release_status) }} · {{ fc.model_name }}</span>
        </template>
      </div>
      <StateBlock :loading="loading" :empty="!loading && !fc?.points?.length" :empty-text="t('fc_none')" :height="340">
        <ChartCanvas :data="chart" :options="opts" :height="340" />
      </StateBlock>
    </div>

    <div class="grid g4 stagger" style="margin-top: 18px" v-if="outlook.length">
      <div v-for="d in outlook" :key="d.key" class="card card-pad day lift">
        <span class="eyebrow" style="color: var(--text-tertiary)">{{ d.title }}</span>
        <p class="small muted" style="margin-top: 2px; text-transform: capitalize">{{ fmtDay(d.t) }}</p>
        <div class="day-v num"><CountUp :value="d.avg" :decimals="cfg.param(param)?.decimals ?? 1" /><small>{{ cfg.param(param)?.unit }}</small></div>
        <LevelBadge :param="param" :value="d.avg" />
        <p class="small muted num" style="margin-top: 8px">{{ t('min') }} {{ cfg.fmt(param, d.min) }} · {{ t('max') }} {{ cfg.fmt(param, d.max) }}</p>
      </div>
      <div class="card card-pad day best">
        <span class="eyebrow"><AppIcon icon="solar:sun-fog-linear" :width="14" />{{ t('best_window') }}</span>
        <template v-if="best">
          <div class="day-v num" style="font-size: 26px">{{ fmtTime(best.from) }}–{{ fmtTime(best.to) }}</div>
          <p class="small">{{ cfg.fmt(param, best.val) }} {{ cfg.param(param)?.unit }} · <LevelBadge :param="param" :value="best.val" /></p>
        </template>
        <p v-else class="small muted" style="margin-top: 10px">{{ t('best_none') }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import ChartCanvas from '@/components/charts/ChartCanvas.vue'
import CountUp from '@/components/CountUp.vue'
import LevelBadge from '@/components/LevelBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useConfigStore } from '@/stores/config'
import { useLiveStore } from '@/stores/live'
import { lang, t, tl } from '@/i18n'
import { fmtDateTime, fmtDay, fmtTime } from '@/utils/format'

const cfg = useConfigStore()
const live = useLiveStore()
const route = useRoute()
const router = useRouter()
const nodes = ref([])
const scope = ref(route.query.node ? `node:${route.query.node}` : `city:${route.query.city || 'tirana'}`)
const param = ref(cfg.param(route.query.param)?.forecast ? route.query.param : 'pm25')
const fc = ref(null)
const hist = ref([])
const loading = ref(false)

const scopeLabel = computed(() => {
  void lang.value
  const [kind, key] = scope.value.split(':')
  if (kind === 'city') return tl(cfg.city(key)?.name)
  const n = nodes.value.find((x) => x.name === key)
  return n ? tl(n.label) : key
})

async function load() {
  loading.value = true
  const [kind, key] = scope.value.split(':')
  const q = kind === 'city' ? { city: key } : { node: key }
  try {
    const [f, h] = await Promise.all([
      api.forecast({ ...q, param: param.value }),
      api.timeseries({ ...q, param: param.value, period: '3d', bucket: 3600 }),
    ])
    fc.value = f
    hist.value = h.points
  } catch { fc.value = null } finally { loading.value = false }
  router.replace({ query: { [kind]: key, param: param.value } }).catch(() => {})
}

const color = computed(() => cfg.param(param.value)?.color || '#138760')
const chart = computed(() => {
  const obs = hist.value.slice(-48)
  const fut = fc.value?.points || []
  const labels = [...obs.map((p) => p.t), ...fut.map((p) => p.t)]
  const n0 = obs.length
  const pad = (arr, before) => (before ? [...Array(n0).fill(null), ...arr] : [...arr, ...Array(fut.length).fill(null)])
  const joinLast = n0 ? [obs[n0 - 1].v] : []
  return {
    labels: labels.map((x) => fmtDateTime(x)),
    datasets: [
      { label: t('band95'), data: pad(fut.map((p) => p.hi95), true), borderWidth: 0, backgroundColor: color.value + '18', fill: '+1', pointRadius: 0 },
      { label: '_lo95', data: pad(fut.map((p) => p.lo95), true), borderWidth: 0, fill: false, pointRadius: 0 },
      { label: t('band80'), data: pad(fut.map((p) => p.hi80), true), borderWidth: 0, backgroundColor: color.value + '30', fill: '+1', pointRadius: 0 },
      { label: '_lo80', data: pad(fut.map((p) => p.lo80), true), borderWidth: 0, fill: false, pointRadius: 0 },
      { label: t('observed'), data: pad(obs.map((p) => p.v), false), borderColor: '#16251F', borderWidth: 2, pointRadius: 0, tension: 0.3 },
      { label: t('predicted'), data: [...Array(Math.max(0, n0 - 1)).fill(null), ...joinLast, ...fut.map((p) => p.v)], borderColor: color.value, borderWidth: 2.6, borderDash: [6, 4], pointRadius: 0, tension: 0.3 },
    ],
  }
})
const opts = {
  elements: { point: { radius: 0, hoverRadius: 4 } },
  scales: { x: { ticks: { maxTicksLimit: 9 } } },
  plugins: { legend: { labels: { filter: (item) => !item.text.startsWith('_') } } },
}

const outlook = computed(() => {
  const pts = fc.value?.points || []
  const days = new Map()
  for (const p of pts) {
    const key = new Date(p.t).toLocaleDateString('en-CA', { timeZone: 'Europe/Tirane' })
    if (!days.has(key)) days.set(key, { key, t: p.t, vals: [] })
    days.get(key).vals.push(p.v)
  }
  const titles = [t('today'), t('tomorrow'), t('after_tomorrow')]
  return [...days.values()].slice(0, 3).map((d, i) => ({
    ...d, title: titles[i], avg: d.vals.reduce((a, b) => a + b, 0) / d.vals.length, min: Math.min(...d.vals), max: Math.max(...d.vals),
  }))
})
// lowest 3-hour mean within the next 24 h (ported from the original engine's bestWindow)
const best = computed(() => {
  const pts = (fc.value?.points || []).slice(0, 24)
  let b = null
  for (let i = 0; i + 2 < pts.length; i++) {
    const m = (pts[i].v + pts[i + 1].v + pts[i + 2].v) / 3
    if (!b || m < b.val) b = { val: m, from: pts[i].t, to: new Date(new Date(pts[i + 2].t).getTime() + 3600e3).toISOString() }
  }
  const cur = hist.value.length ? hist.value[hist.value.length - 1].v : null
  return b && (cur == null || b.val < cur * 0.95) ? b : null
})

watch([scope, param], load)
let off
onMounted(async () => {
  nodes.value = (await api.nodes().catch(() => ({ nodes: [] }))).nodes
  load()
  off = live.onEvent((type) => { if (type === 'forecast') load() })
})
onUnmounted(() => off?.())
</script>

<style scoped>
.controls { padding: 16px 18px; display: flex; flex-wrap: wrap; gap: 16px 28px; margin: 22px 0 18px; }
.tag { display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 10px; border-radius: 100px; background: var(--surface-muted); font-size: 11.5px; font-weight: 600; color: var(--text-secondary); }
.tag.production_candidate { background: var(--green-100); color: var(--green-700); }
.tag.experimental { background: var(--amber-100); color: #9A5B00; }
.day-v { font-family: var(--font-display); font-size: 32px; font-weight: 600; margin: 10px 0 8px; letter-spacing: -.03em; }
.day-v small { font-size: 13px; color: var(--text-tertiary); margin-left: 4px; font-weight: 500; }
.best { background: linear-gradient(155deg, var(--green-50), #fff); }
</style>
