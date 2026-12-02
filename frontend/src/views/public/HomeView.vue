<template>
  <div>
    <section class="hero">
      <div class="leaves" aria-hidden="true">
        <span v-for="i in 9" :key="i" :style="leafStyle(i)">
          <AppIcon icon="solar:leaf-bold" :width="14 + (i % 4) * 8" />
        </span>
      </div>
      <svg class="waves" viewBox="0 0 1440 120" preserveAspectRatio="none" aria-hidden="true">
        <path class="w1" d="M0,64 C240,112 480,16 720,48 C960,80 1200,112 1440,64 L1440,120 L0,120 Z" />
        <path class="w2" d="M0,88 C300,40 540,120 820,84 C1100,48 1260,96 1440,80 L1440,120 L0,120 Z" />
      </svg>
      <div class="wrap hero-in">
        <div class="hero-copy fade-in">
          <span class="eyebrow" style="color: var(--leaf)"><i class="dot live" style="background: var(--leaf)"></i>{{ t('hero_eyebrow') }}</span>
          <h1>{{ t('hero_t') }}</h1>
          <p>{{ t('hero_b') }}</p>
          <div class="row wrapx" style="margin-top: 26px; gap: 12px">
            <RouterLink to="/map" class="btn btn-primary"><AppIcon icon="solar:map-point-wave-bold" :width="17" />{{ t('hero_cta_map') }}</RouterLink>
            <RouterLink to="/dashboards" class="btn hero-ghost"><AppIcon icon="solar:chart-2-linear" :width="17" />{{ t('hero_cta_dash') }}</RouterLink>
          </div>
        </div>
        <div class="hero-stats stagger">
          <div class="hs"><b><CountUp :value="ov?.nodes" /></b><span class="hs-l">{{ t('stat_nodes') }}</span></div>
          <div class="hs"><b><CountUp :value="ov?.status_counts?.online || 0" /></b><span class="hs-l">{{ t('stat_online') }}</span></div>
          <div class="hs"><b><CountUp :value="ov?.readings_24h" /></b><span class="hs-l">{{ t('stat_readings') }}</span></div>
          <div class="hs"><b><CountUp :value="ov?.readings_total" /></b><span class="hs-l">{{ t('stat_total') }}</span></div>
        </div>
      </div>
    </section>

    <section class="wrap page">
      <div class="row wrapx" style="justify-content: space-between; margin-bottom: 16px">
        <div>
          <span class="eyebrow"><AppIcon icon="solar:city-linear" :width="14" />{{ t('aqi') }}</span>
          <h2 class="h-page" style="font-size: 26px">{{ t('now_in_cities') }}</h2>
        </div>
        <span class="small muted" v-if="ov">{{ t('updated') }} {{ fmtTime(ov.generated_at) }}</span>
      </div>
      <StateBlock :loading="!ov && !err" :error="err" :height="230" @retry="load">
        <div class="grid g3 stagger">
          <CityCard v-for="c in ov.city_summaries" :key="c.key" :city="c" @open="(k) => router.push({ path: '/map', query: { city: k } })" />
        </div>
      </StateBlock>

      <div class="grid g2" style="margin-top: 26px">
        <div class="card card-pad">
          <div class="row" style="margin-bottom: 12px">
            <h3 class="sec-title">{{ t('feed_title') }}</h3><div class="spacer"></div><LiveBadge />
          </div>
          <TransitionGroup name="feed" tag="div" class="feed">
            <div v-for="f in feed" :key="f.node + f.measured_at" class="feed-row">
              <i class="dot" :style="{ background: cfg.levelInfo('pm25', f.values?.pm25).color }"></i>
              <span class="feed-n">{{ nodeLabel(f.node) }}</span>
              <span class="num">PM2.5 <b>{{ cfg.fmt('pm25', f.values?.pm25) }}</b></span>
              <span class="num">{{ cfg.fmt('temperature', f.values?.temperature) }}°C</span>
              <span class="muted small num">{{ fmtTime(f.measured_at) }}</span>
            </div>
          </TransitionGroup>
          <p v-if="!feed.length" class="muted small" style="padding: 18px 0">{{ t('feed_wait') }}</p>
        </div>
        <div class="card card-pad how">
          <h3 class="sec-title">{{ t('how_t') }}</h3>
          <div v-for="(s, i) in steps" :key="i" class="step">
            <u><AppIcon :icon="s.icon" :width="18" /></u>
            <div><b>{{ t(s.t) }}</b><p>{{ t(s.b) }}</p></div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import CountUp from '@/components/CountUp.vue'
import CityCard from '@/components/CityCard.vue'
import LiveBadge from '@/components/LiveBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useConfigStore } from '@/stores/config'
import { useLiveStore } from '@/stores/live'
import { t, tl } from '@/i18n'
import { fmtTime } from '@/utils/format'

const router = useRouter()
const cfg = useConfigStore()
const live = useLiveStore()
const ov = ref(null)
const err = ref(null)
const nodes = ref([])
const feed = computed(() => live.feed.slice(0, 7))
const steps = [
  { icon: 'solar:cpu-bolt-linear', t: 'step1_t', b: 'step1_b' },
  { icon: 'solar:graph-up-linear', t: 'step2_t', b: 'step2_b' },
  { icon: 'solar:global-linear', t: 'step3_t', b: 'step3_b' },
]

async function load() {
  try {
    ov.value = await api.overview()
    err.value = null
  } catch (e) { err.value = e }
}
function nodeLabel(name) {
  const n = nodes.value.find((x) => x.name === name)
  return n ? tl(n.label) : name
}
function leafStyle(i) {
  return { left: `${(i * 37) % 100}%`, top: `${10 + (i * 23) % 70}%`, animationDelay: `${i * 0.7}s`, animationDuration: `${7 + (i % 4) * 2}s`, opacity: 0.08 + (i % 3) * 0.05 }
}

let timer, debounce, off
onMounted(async () => {
  load()
  api.nodes().then((d) => { nodes.value = d.nodes }).catch(() => {})
  timer = setInterval(load, 60000)
  off = live.onEvent((type) => {
    if (type !== 'measurement') return
    clearTimeout(debounce)
    debounce = setTimeout(load, 4000)
  })
})
onUnmounted(() => { clearInterval(timer); clearTimeout(debounce); off?.() })
</script>

<style scoped>
.hero { position: relative; overflow: hidden; color: #fff; background: radial-gradient(900px 420px at 78% 30%, rgba(34,167,116,.45), transparent 70%), linear-gradient(135deg, var(--green-950), var(--green-800) 55%, var(--green-700)); background-size: 100% 100%, 200% 200%; animation: hero-shift 18s ease-in-out infinite alternate; }
@keyframes hero-shift { from { background-position: 0 0, 0% 50%; } to { background-position: 0 0, 100% 50%; } }
.leaves span { position: absolute; color: var(--leaf); animation: sc-float 9s ease-in-out infinite; }
.waves { position: absolute; left: 0; right: 0; bottom: -1px; width: 100%; height: 90px; }
.waves .w1 { fill: rgba(255,255,255,.06); animation: wave 11s ease-in-out infinite alternate; }
.waves .w2 { fill: var(--surface-page); animation: wave 14s ease-in-out infinite alternate-reverse; }
@keyframes wave { from { transform: translateX(0); } to { transform: translateX(-40px); } }
.hero-in { position: relative; display: grid; grid-template-columns: 1.15fr .85fr; gap: 50px; align-items: center; padding-top: 70px; padding-bottom: 110px; }
.hero h1 { font-size: 48px; line-height: 1.06; margin-top: 18px; max-width: 15ch; }
.hero p { margin-top: 16px; font-size: 16px; line-height: 1.65; color: rgba(255,255,255,.75); max-width: 54ch; }
.hero-ghost { border: 1px solid rgba(255,255,255,.25); color: #fff; background: rgba(255,255,255,.06); }
.hero-ghost:hover { background: rgba(255,255,255,.12); color: #fff; }
.hero-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.hs { border: 1px solid rgba(255,255,255,.13); background: rgba(255,255,255,.05); border-radius: 16px; padding: 18px; backdrop-filter: blur(6px); transition: transform 200ms, border-color 200ms; }
.hs:hover { transform: translateY(-3px); border-color: rgba(142,228,184,.5); }
.hs b { display: block; font-family: var(--font-display); font-size: 31px; font-weight: 600; letter-spacing: -.03em; }
.hs .hs-l { display: block; font-size: 12px; color: rgba(255,255,255,.6); margin-top: 4px; }
.feed { display: flex; flex-direction: column; }
.feed-row { display: grid; grid-template-columns: 10px 1fr auto auto auto; gap: 12px; align-items: center; padding: 9px 0; border-top: 1px solid var(--border-subtle); font-size: 13px; }
.feed-n { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.feed-enter-active { transition: all 500ms cubic-bezier(.32,.72,0,1); }
.feed-enter-from { opacity: 0; transform: translateX(-16px); background: var(--green-50); }
.feed-leave-active { display: none; }
.how { background: linear-gradient(160deg, #fff, var(--green-50)); }
.step { display: flex; gap: 14px; padding: 14px 0; border-top: 1px solid var(--border-subtle); }
.step:first-of-type { border-top: none; margin-top: 8px; }
.step u { width: 38px; height: 38px; border-radius: 12px; background: var(--green-100); color: var(--green-600); display: flex; align-items: center; justify-content: center; flex-shrink: 0; text-decoration: none; }
.step b { font-size: 14px; }
.step p { font-size: 13px; color: var(--text-secondary); margin-top: 3px; line-height: 1.55; }
@media (max-width: 960px) { .hero-in { grid-template-columns: 1fr; padding-top: 44px; } .hero h1 { font-size: 34px; } }
</style>
