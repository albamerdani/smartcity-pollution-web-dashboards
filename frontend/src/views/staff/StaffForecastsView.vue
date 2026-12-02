<template>
  <div>
    <div class="row wrapx" style="justify-content: space-between; margin-bottom: 18px">
      <div>
        <span class="eyebrow"><AppIcon icon="solar:cpu-bolt-linear" :width="14" />{{ t('staff_area') }}</span>
        <h1 class="h-page" style="font-size: 26px">{{ t('st_forecasts') }}</h1>
      </div>
      <div class="row wrapx">
        <select class="sel" v-model="genVersion" :title="t('st_version')">
          <option value="">{{ t('st_active') }}: {{ models?.active }}</option>
          <option v-for="m in models?.versions || []" :key="m.version" :value="m.version">{{ m.version }}</option>
        </select>
        <button class="btn btn-primary" :disabled="busy.gen" @click="generate">
          <AppIcon icon="solar:play-circle-bold" :width="17" :class="{ spin: busy.gen }" />{{ t('st_generate') }}
        </button>
      </div>
    </div>

    <div class="grid g3 stagger" style="margin-bottom: 18px">
      <div class="card card-pad">
        <p class="label">{{ t('st_active') }} {{ t('model').toLowerCase() }}</p>
        <b class="mono">{{ models?.active || '–' }}</b>
        <p class="small muted" style="margin-top: 6px">{{ activeInfo?.training_rows ? fmtInt(activeInfo.training_rows) + ' ' + t('samples') : '' }} · cutoff {{ activeInfo?.source_data_cutoff || '–' }}</p>
      </div>
      <div class="card card-pad">
        <p class="label">{{ t('st_runs') }}</p>
        <b>{{ lastRun ? fmtDateTime(lastRun.finished_at || lastRun.created_at) : '–' }}</b>
        <p class="small muted" style="margin-top: 6px" v-if="lastRun">{{ fmtInt(lastRun.points) }} · {{ lastRun.trigger }} · {{ (lastRun.duration_ms / 1000).toFixed(1) }} s</p>
      </div>
      <div class="card card-pad">
        <p class="label">{{ t('st_retrain') }}</p>
        <div class="row wrapx">
          <input class="input" style="width: 90px" type="number" min="14" max="720" v-model.number="trainDays" :title="t('st_history_days')" />
          <label class="small row" style="gap: 6px"><input type="checkbox" v-model="trainActivate" />{{ t('st_activate') }}</label>
          <button class="btn btn-dark btn-sm" :disabled="busy.train || trainingActive" @click="train">
            <AppIcon icon="solar:refresh-circle-linear" :width="15" :class="{ spin: trainingActive }" />{{ t('st_retrain') }}
          </button>
        </div>
        <p class="small muted" style="margin-top: 6px">{{ t('st_retrain_note') }}</p>
      </div>
    </div>

    <div class="grid g2">
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('st_runs') }}</h3>
        <div class="tbl-wrap" style="margin-top: 8px; max-height: 380px; overflow-y: auto">
          <table class="tbl">
            <thead><tr><th>#</th><th>{{ t('when') }}</th><th>Trigger</th><th>Status</th><th>{{ t('origin') }}</th><th>Pts</th></tr></thead>
            <tbody>
              <tr v-for="r in runs" :key="r.id" class="click" :class="{ sel: run?.id === r.id }" @click="openRun(r.id)">
                <td class="num">{{ r.id }}</td>
                <td class="num small">{{ fmtDateTime(r.created_at) }}</td>
                <td class="small">{{ r.trigger }}<span v-if="r.requested_by" class="muted"> · {{ r.requested_by }}</span></td>
                <td><span class="st" :class="r.status">{{ t('st_' + r.status) }}</span></td>
                <td class="num small">{{ fmtDateTime(r.origin) }}</td>
                <td class="num">{{ fmtInt(r.points) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div class="card card-pad">
        <h3 class="sec-title">{{ t('st_models') }}</h3>
        <div class="tbl-wrap" style="margin-top: 8px; max-height: 380px; overflow-y: auto">
          <table class="tbl">
            <thead><tr><th>{{ t('st_version') }}</th><th>PM2.5</th><th>Temp</th><th></th></tr></thead>
            <tbody>
              <tr v-for="m in models?.versions || []" :key="m.version" class="click" :class="{ sel: metricsVersion === m.version }" @click="loadMetrics(m.version)">
                <td><span class="mono small">{{ m.version }}</span> <span v-if="m.active" class="st succeeded">{{ t('st_active') }}</span></td>
                <td class="small">{{ m.targets?.pm25_ugm3?.champion }}<br /><span class="muted">{{ m.targets?.pm25_ugm3?.release_status }}</span></td>
                <td class="small">{{ m.targets?.temperature_c?.champion }}</td>
                <td><button v-if="!m.active" class="btn btn-ghost btn-sm" @click.stop="activate(m.version)">{{ t('st_activate') }}</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <Transition name="slide">
      <div class="card card-pad" style="margin-top: 18px" v-if="run">
        <div class="row wrapx">
          <h3 class="sec-title">{{ t('st_inspect') }} #{{ run.id }}</h3>
          <span class="small muted">{{ run.model_version }} · {{ t('origin') }} {{ fmtDateTime(run.origin) }}</span>
          <div class="spacer"></div>
          <select class="sel" v-model="inspect.node"><option v-for="n in runNodes" :key="n" :value="n">{{ n }}</option></select>
          <select class="sel" v-model="inspect.param"><option v-for="p in runParams" :key="p" :value="p">{{ p }}</option></select>
        </div>
        <p v-if="run.error" class="small" style="color: var(--red-500); margin-top: 8px">{{ run.error }}</p>
        <ChartCanvas v-if="runChart" :data="runChart" :options="{ elements: { point: { radius: 0 } }, plugins: { legend: { labels: { filter: (i) => !i.text.startsWith('_') } } } }" :height="260" />
        <div class="grid g2" style="margin-top: 14px">
          <div>
            <p class="label">{{ t('st_eligibility') }}</p>
            <div class="tbl-wrap" style="max-height: 300px; overflow-y: auto">
              <table class="tbl">
                <thead><tr><th>{{ t('node') }}</th><th>Target</th><th>Status</th><th>Coverage</th></tr></thead>
                <tbody>
                  <tr v-for="(e, i) in run.eligibility" :key="i">
                    <td class="small">{{ e.sensor_id }}<span v-if="e.model_sensor_id && e.model_sensor_id !== e.sensor_id" class="muted"> → {{ e.model_sensor_id }}</span></td>
                    <td class="small">{{ e.param || e.target }}</td>
                    <td><span class="st" :class="e.eligibility_reason === 'ACTIVE' ? 'succeeded' : 'queued'">{{ e.eligibility_reason }}</span></td>
                    <td class="num small">{{ pct(e.recent_coverage) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <div>
            <p class="label">{{ t('st_aliases') }}</p>
            <div v-for="(v, k) in run.aliases" :key="k" class="alias"><b>{{ k }}</b><AppIcon icon="solar:arrow-right-linear" :width="14" /><span class="mono">{{ v }}</span></div>
            <p v-if="!Object.keys(run.aliases || {}).length" class="small muted">–</p>
          </div>
        </div>
      </div>
    </Transition>

    <div class="card card-pad" style="margin-top: 18px" v-if="metrics">
      <h3 class="sec-title">{{ t('st_metrics') }} · <span class="mono">{{ metrics.version }}</span></h3>
      <p class="sec-sub">test {{ metrics.split?.test_start }} → {{ metrics.split?.test_end }}</p>
      <div class="tbl-wrap" style="margin-top: 10px">
        <table class="tbl">
          <thead><tr><th>Target</th><th>Champion</th><th>Status</th><th>MAE</th><th>RMSE</th><th>R²</th><th>n</th><th>Cov. 80%</th><th>Cov. 95%</th></tr></thead>
          <tbody>
            <tr v-for="row in metricRows" :key="row.target">
              <td><b>{{ row.target }}</b></td><td class="small">{{ row.champion }}</td>
              <td><span class="st" :class="row.status === 'production_candidate' ? 'succeeded' : 'queued'">{{ row.status }}</span></td>
              <td class="num">{{ num(row.mae) }}</td><td class="num">{{ num(row.rmse) }}</td><td class="num">{{ num(row.r2) }}</td>
              <td class="num">{{ row.n }}</td><td class="num">{{ pct(row.cov80) }}</td><td class="num">{{ pct(row.cov95) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-for="(why, tg) in metrics.skipped_targets" :key="tg" class="small muted" style="margin-top: 6px">{{ tg }}: {{ why }}</p>
    </div>

    <div class="card card-pad" style="margin-top: 18px">
      <h3 class="sec-title">{{ t('st_jobs') }}</h3>
      <div v-for="j in jobs" :key="j.id" class="job">
        <div class="row wrapx"><span class="st" :class="j.status">{{ t('st_' + j.status) }}</span><b class="small">#{{ j.id }} · {{ j.source }} · {{ j.history_days }} d</b>
          <span class="small muted">{{ fmtDateTime(j.created_at) }} · {{ j.requested_by || 'system' }}</span><div class="spacer"></div>
          <span class="mono small">{{ j.model_version }}</span><span v-if="j.activated" class="st succeeded">{{ t('st_active') }}</span></div>
        <pre v-if="j.log">{{ j.log }}</pre>
      </div>
      <p v-if="!jobs.length" class="small muted">–</p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import ChartCanvas from '@/components/charts/ChartCanvas.vue'
import { useLiveStore } from '@/stores/live'
import { t } from '@/i18n'
import { fmtDateTime, fmtInt, pct } from '@/utils/format'

const live = useLiveStore()
const runs = ref([])
const models = ref(null)
const jobs = ref([])
const run = ref(null)
const metrics = ref(null)
const metricsVersion = ref(null)
const runSeries = ref(null)
const genVersion = ref('')
const trainDays = ref(180)
const trainActivate = ref(true)
const busy = reactive({ gen: false, train: false })
const inspect = reactive({ node: '', param: 'pm25' })

const lastRun = computed(() => runs.value.find((r) => r.status === 'succeeded'))
const activeInfo = computed(() => models.value?.versions.find((v) => v.active))
const trainingActive = computed(() => jobs.value.some((j) => ['queued', 'running'].includes(j.status)))
const runNodes = computed(() => [...new Set((run.value?.series || []).map((s) => s.node))].sort())
const runParams = computed(() => [...new Set((run.value?.series || []).filter((s) => s.node === inspect.node).map((s) => s.param))].sort())
const num = (v) => (v === '' || v == null || Number.isNaN(Number(v)) ? '–' : Number(v).toFixed(2))

const metricRows = computed(() => {
  if (!metrics.value) return []
  return Object.entries(metrics.value.targets).map(([target, info]) => {
    const test = metrics.value.metrics.find((m) => m.target === target && m.stage === 'test' && m.model_name === info.champion_name) || {}
    const cov = metrics.value.metrics.find((m) => m.target === target && m.stage === 'test_interval_coverage') || {}
    return { target, champion: info.champion_name, status: info.release_status, mae: test.mae, rmse: test.rmse, r2: test.r2, n: test.n, cov80: cov.coverage_80 === '' ? null : Number(cov.coverage_80), cov95: cov.coverage_95 === '' ? null : Number(cov.coverage_95) }
  })
})

const runChart = computed(() => {
  const pts = runSeries.value?.points
  if (!pts?.length) return null
  return {
    labels: pts.map((p) => fmtDateTime(p.t)),
    datasets: [
      { label: '95%', data: pts.map((p) => p.hi95), borderWidth: 0, backgroundColor: 'rgba(19,135,96,.12)', fill: '+1' },
      { label: '_lo95', data: pts.map((p) => p.lo95), borderWidth: 0, fill: false },
      { label: '80%', data: pts.map((p) => p.hi80), borderWidth: 0, backgroundColor: 'rgba(19,135,96,.22)', fill: '+1' },
      { label: '_lo80', data: pts.map((p) => p.lo80), borderWidth: 0, fill: false },
      { label: t('predicted'), data: pts.map((p) => p.v), borderColor: '#138760', borderWidth: 2.4, tension: 0.3 },
    ],
  }
})

async function refresh() {
  const [r, m, j] = await Promise.all([api.staffRuns(), api.staffModels(), api.staffJobs()])
  runs.value = r; models.value = m; jobs.value = j
  if (!metricsVersion.value && m.active) loadMetrics(m.active)
}
async function openRun(id) {
  run.value = await api.staffRun(id)
  if (!runNodes.value.includes(inspect.node)) inspect.node = runNodes.value[0] || ''
  loadSeries()
}
async function loadSeries() {
  runSeries.value = run.value && inspect.node ? await api.staffRunSeries(run.value.id, inspect.node, inspect.param) : null
}
async function loadMetrics(v) { metricsVersion.value = v; metrics.value = await api.staffModelMetrics(v) }
async function generate() {
  busy.gen = true
  try { await api.staffGenerate({ model_version: genVersion.value }); await refresh() } finally { busy.gen = false }
}
async function train() {
  busy.train = true
  try { await api.staffTrain({ source: 'db', history_days: trainDays.value, activate: trainActivate.value }); await refresh() }
  catch (e) { alert(e.response?.data?.detail || e.message) } finally { busy.train = false }
}
async function activate(v) { await api.staffActivate(v); await refresh() }

watch(() => inspect.node, () => { if (!runParams.value.includes(inspect.param)) inspect.param = runParams.value[0] || 'pm25'; loadSeries() })
watch(() => inspect.param, loadSeries)

let timer, off
onMounted(async () => {
  await refresh()
  if (lastRun.value) openRun(lastRun.value.id)
  timer = setInterval(() => {
    if (runs.value.some((r) => ['queued', 'running'].includes(r.status)) || trainingActive.value) refresh()
  }, 4000)
  off = live.onEvent((type) => { if (type === 'forecast' || type === 'model') refresh() })
})
onUnmounted(() => { clearInterval(timer); off?.() })
</script>

<style scoped>
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }
.st { display: inline-flex; align-items: center; height: 22px; padding: 0 9px; border-radius: 100px; font-size: 10.5px; font-weight: 700; background: var(--surface-muted); color: var(--text-secondary); white-space: nowrap; }
.st.succeeded { background: var(--green-100); color: var(--green-700); }
.st.failed { background: var(--red-100); color: var(--red-500); }
.st.running { background: var(--blue-100); color: var(--blue-500); animation: admpulse 1.4s infinite; }
.st.queued { background: var(--amber-100); color: #9A5B00; }
@keyframes admpulse { 50% { opacity: .5; } }
tr.sel { background: var(--green-50); }
.alias { display: flex; align-items: center; gap: 8px; font-size: 12.5px; padding: 6px 0; border-bottom: 1px solid var(--border-subtle); }
.job { border-top: 1px solid var(--border-subtle); padding: 10px 0; }
.job pre { background: var(--surface-subtle); border-radius: 10px; padding: 10px 12px; font-size: 11.5px; white-space: pre-wrap; margin: 8px 0 0; max-height: 200px; overflow: auto; }
.slide-enter-active { animation: sc-fade 360ms both; }
</style>
