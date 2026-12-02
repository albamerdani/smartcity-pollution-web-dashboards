<template>
  <div class="wrap page">
    <div class="row wrapx head">
      <div>
        <span class="eyebrow"><AppIcon icon="solar:map-point-wave-linear" :width="14" />OpenStreetMap · {{ t('live') }}</span>
        <h1 class="h-page">{{ t('map_title') }}</h1>
        <p class="lede">{{ t('map_sub') }}</p>
      </div>
      <LiveBadge />
    </div>

    <div class="card controls fade-in">
      <div class="ctl">
        <span class="label">{{ t('param') }}</span>
        <div class="row wrapx" style="gap: 6px">
          <button v-for="p in paramChips" :key="p.key" class="chip" :class="{ on: q.param === p.key }" @click="q.param = p.key">
            <i :style="{ background: p.color }"></i>{{ tl(p.label) }}<AppIcon v-if="p.zones" icon="solar:widget-4-linear" :width="12" />
          </button>
        </div>
      </div>
      <div class="ctl">
        <span class="label">{{ t('city') }}</span>
        <div class="seg">
          <button :class="{ on: q.city === '*' }" @click="q.city = '*'">{{ t('all') }}</button>
          <button v-for="c in cfg.cities" :key="c.key" :class="{ on: q.city === c.key }" @click="q.city = c.key">{{ tl(c.name) }}</button>
        </div>
      </div>
      <div class="ctl wide">
        <span class="label">{{ t('when') }}</span>
        <div class="seg timeline">
          <button v-for="w in timeline" :key="w.key" :class="{ on: q.when === w.key }" @click="q.when = w.key">{{ tl(w.label) }}</button>
        </div>
      </div>
      <div class="ctl">
        <span class="label">&nbsp;</span>
        <div class="row wrapx">
          <div class="seg">
            <button :class="{ on: q.source === 'measured' }" @click="q.source = 'measured'"><AppIcon icon="solar:radar-2-linear" :width="13" /> {{ t('src_measured') }}</button>
            <button :class="{ on: q.source === 'forecast' }" :disabled="!forecastable" @click="q.source = 'forecast'"><AppIcon icon="solar:cpu-bolt-linear" :width="13" /> {{ t('src_forecast') }}</button>
          </div>
          <div class="seg" v-if="q.source === 'measured' && q.when !== 'now'">
            <button :class="{ on: q.mode === 'snapshot' }" @click="q.mode = 'snapshot'">{{ t('mode_snapshot') }}</button>
            <button :class="{ on: q.mode === 'window' }" @click="q.mode = 'window'">{{ t('mode_window') }}</button>
          </div>
        </div>
      </div>
      <Transition name="slide">
        <div class="ctl wide" v-if="q.source === 'forecast' && q.when === 'now'">
          <span class="label">{{ t('horizon') }}</span>
          <div class="row wrapx" style="gap: 6px">
            <button v-for="h in cfg.horizons" :key="h" class="chip" :class="{ on: Number(q.horizon) === h }" @click="q.horizon = h">+{{ h }} h</button>
          </div>
        </div>
      </Transition>
    </div>

    <div class="mapbox card">
      <EnvMap :state="state" :param="q.param" :city="q.city" :flashes="live.flashes" @select="(n) => (selected = n)" />
      <div class="ov ov-tl">
        <div class="ovcard">
          <b>{{ headline }}</b>
          <span class="muted small">{{ subline }}</span>
        </div>
      </div>
      <div class="ov ov-bl"><div class="ovcard"><LevelLegend :param="q.param" /><p class="zn small muted" v-if="cfg.param(q.param)?.zones">{{ t('zones_note') }}</p></div></div>
      <div v-if="loading" class="ov ov-c"><div class="spinner spin"></div></div>
      <Transition name="panel">
        <aside v-if="node" class="panel">
          <div class="row"><h3 style="font-size: 16px">{{ tl(node.label) }}</h3><div class="spacer"></div>
            <button class="btn btn-ghost btn-sm" style="width: 32px; padding: 0" @click="selected = null"><AppIcon icon="solar:close-circle-linear" :width="17" /></button></div>
          <p class="small muted" style="margin-top: 2px">{{ node.address || tl(cfg.city(node.city)?.name) }}</p>
          <div class="row" style="margin: 10px 0 12px; gap: 8px">
            <span class="lvl" :style="{ background: statusColor(node.status) }">{{ t('status_' + node.status) }}</span>
            <span class="small muted" v-if="node.age_seconds != null && q.source === 'measured'">{{ fmtAge(node.age_seconds) }} {{ t('ago') }}</span>
          </div>
          <div class="pvals">
            <div v-for="p in cfg.publicParams" :key="p.key" class="pv" :class="{ hl: p.key === q.param }">
              <span><i :style="{ background: node.levels?.[p.key]?.color }"></i>{{ tl(p.label) }}</span>
              <b class="num">{{ cfg.fmt(p.key, node.values?.[p.key]) }} <small>{{ p.unit }}</small></b>
            </div>
          </div>
          <div style="margin-top: 14px">
            <p class="label">{{ tl(cfg.param(q.param)?.label) }} · 24 h</p>
            <ChartCanvas v-if="spark" :data="spark" :options="sparkOpts" :height="120" />
          </div>
          <RouterLink class="btn btn-ghost btn-sm" style="margin-top: 12px; width: 100%" :to="{ path: '/forecast', query: { node: node.name, param: forecastable ? q.param : 'pm25' } }">
            <AppIcon icon="solar:graph-up-linear" :width="15" />{{ t('fc_title') }}
          </RouterLink>
        </aside>
      </Transition>
    </div>

    <div class="grid g3 stagger" style="margin-top: 18px" v-if="state">
      <CityCard v-for="c in state.cities" :key="c.key + q.when + q.source" :city="c" @open="(k) => (q.city = k)" />
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import LiveBadge from '@/components/LiveBadge.vue'
import LevelLegend from '@/components/LevelLegend.vue'
import CityCard from '@/components/CityCard.vue'
import ChartCanvas from '@/components/charts/ChartCanvas.vue'
import EnvMap from '@/components/map/EnvMap.vue'
import { useConfigStore } from '@/stores/config'
import { useLiveStore } from '@/stores/live'
import { lang, t, tl } from '@/i18n'
import { fmtAge, fmtDateTime, fmtTime } from '@/utils/format'

const cfg = useConfigStore()
const live = useLiveStore()
const route = useRoute()
const router = useRouter()

const q = reactive({
  param: route.query.param || 'pm25',
  city: route.query.city || '*',
  when: route.query.when || 'now',
  mode: route.query.mode || 'snapshot',
  source: route.query.source || 'measured',
  horizon: Number(route.query.horizon || 6),
})
const state = ref(null)
const loading = ref(false)
const selected = ref(null)
const spark = ref(null)

const timeline = computed(() => [...cfg.windows].reverse())       // oldest → now, reads like a timeline
const paramChips = computed(() => [...cfg.zoneParams, ...cfg.publicParams.filter((p) => !p.zones)])
const forecastable = computed(() => !!cfg.param(q.param)?.forecast)
const node = computed(() => state.value?.nodes.find((n) => n.name === selected.value) || null)
const windowCfg = computed(() => cfg.windows.find((w) => w.key === q.when))

const headline = computed(() => {
  void lang.value
  const s = state.value
  if (!s) return t('loading')
  if (s.source === 'forecast') {
    if (q.when === 'now') return `${t('forecast_for')} ${fmtDateTime(s.at)} (+${q.horizon} h)`
    return `${t('predicted_for_then')}: ${fmtDateTime(s.at)}`
  }
  if (s.mode === 'window') return `${t('window_of')} · ${tl(windowCfg.value?.label)}`
  return q.when === 'now' ? `${t('status_online')} · ${fmtTime(s.at)}` : `${tl(windowCfg.value?.label)} · ${fmtDateTime(s.at)}`
})
const subline = computed(() => {
  const s = state.value
  if (!s) return ''
  if (s.source === 'forecast') {
    const any = s.nodes.some((n) => n.usable)
    return any ? `${t('model')}: ${s.forecast?.model_version || '–'}` : t('no_forecast_yet')
  }
  const rep = s.nodes.filter((n) => n.usable).length
  return `${rep} / ${s.nodes.length} ${t('nodes')} ${t('reporting')}`
})
const sparkOpts = { plugins: { legend: { display: false } }, scales: { x: { ticks: { maxTicksLimit: 4 } }, y: { ticks: { maxTicksLimit: 4 } } }, elements: { point: { radius: 0 } } }

function statusColor(s) {
  return { online: '#22A65A', delayed: '#E8C031', offline: '#D0342C', forecast: '#138760' }[s] || '#9AA3A0'
}

async function load() {
  loading.value = true
  try {
    const params = { when: q.when, mode: q.when === 'now' ? 'snapshot' : q.mode, source: q.source, zones: cfg.zoneParams.map((p) => p.key).join(',') }
    if (q.source === 'forecast') params.horizon = q.horizon
    state.value = await api.mapState(params)
  } catch (e) {
    console.warn(e)
  } finally { loading.value = false }
}

async function loadSpark() {
  spark.value = null
  if (!selected.value) return
  try {
    const d = await api.timeseries({ node: selected.value, param: q.param, period: '24h', bucket: 1800 })
    const color = cfg.param(q.param)?.color || '#138760'
    spark.value = {
      labels: d.points.map((p) => fmtTime(p.t)),
      datasets: [{ data: d.points.map((p) => p.v), borderColor: color, backgroundColor: color + '22', fill: true, tension: 0.35, borderWidth: 2 }],
    }
  } catch { spark.value = null }
}

watch(() => ({ ...q }), (now, prev) => {
  if (!forecastable.value && q.source === 'forecast') q.source = 'measured'
  router.replace({ query: { ...q } }).catch(() => {})
  if (!prev || now.when !== prev.when || now.mode !== prev.mode || now.source !== prev.source || now.horizon !== prev.horizon) load()
  if (prev && now.param !== prev.param) loadSpark()
}, { deep: true })
watch(selected, loadSpark)

let timer, debounce, off
onMounted(() => {
  load()
  timer = setInterval(() => { if (q.when === 'now') load() }, live.connected ? 120000 : 60000)
  off = live.onEvent((type) => {
    const relevant = (type === 'measurement' && q.when === 'now' && q.source === 'measured') || (type === 'forecast' && q.source === 'forecast')
    if (!relevant) return
    clearTimeout(debounce)
    debounce = setTimeout(() => { load(); if (selected.value) loadSpark() }, 2500)
  })
})
onUnmounted(() => { clearInterval(timer); clearTimeout(debounce); off?.() })
</script>

<style scoped>
.head { justify-content: space-between; align-items: flex-end; margin-bottom: 18px; }
.controls { padding: 16px 18px; display: flex; flex-wrap: wrap; gap: 16px 26px; margin-bottom: 14px; }
.ctl.wide { flex-basis: 100%; }
.timeline button { min-width: 0; }
.mapbox { position: relative; height: 640px; overflow: hidden; padding: 0; }
.ov { position: absolute; z-index: 600; pointer-events: none; }
.ov > * { pointer-events: auto; }
.ov-tl { left: 14px; top: 14px; }
.ov-bl { left: 14px; bottom: 14px; }
.ov-c { inset: 0; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,.25); }
.ovcard { background: rgba(255,255,255,.95); backdrop-filter: blur(6px); border-radius: 14px; padding: 11px 14px; box-shadow: var(--shadow-md); display: flex; flex-direction: column; gap: 3px; max-width: 330px; animation: sc-fade 360ms both; }
.ovcard b { font-size: 13px; }
.zn { max-width: 230px; margin-top: 8px; line-height: 1.45; }
.spinner { width: 34px; height: 34px; border-radius: 50%; border: 3px solid var(--green-150); border-top-color: var(--green-500); }
.panel { position: absolute; z-index: 700; right: 14px; top: 14px; bottom: 14px; width: 320px; background: #fff; border-radius: 16px; box-shadow: var(--shadow-lg); padding: 16px 18px; overflow-y: auto; }
.pvals { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.pv { border: 1px solid var(--border-subtle); border-radius: 10px; padding: 8px 10px; transition: all 200ms; }
.pv.hl { border-color: var(--green-300); background: var(--green-50); }
.pv span { display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--text-tertiary); font-weight: 600; }
.pv span i { width: 8px; height: 8px; border-radius: 50%; }
.pv b { font-family: var(--font-display); font-size: 17px; display: block; margin-top: 2px; }
.pv small { font-size: 10.5px; color: var(--text-tertiary); font-weight: 500; }
.panel-enter-active, .panel-leave-active { transition: all 320ms cubic-bezier(.32,.72,0,1); }
.panel-enter-from, .panel-leave-to { opacity: 0; transform: translateX(30px); }
.slide-enter-active { animation: sc-fade 300ms both; }
@media (max-width: 760px) { .mapbox { height: 520px; } .panel { left: 10px; right: 10px; top: auto; height: 62%; width: auto; } }
</style>
