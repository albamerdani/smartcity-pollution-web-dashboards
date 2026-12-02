<template>
  <div class="wrap page">
    <span class="eyebrow"><AppIcon icon="solar:health-linear" :width="14" />{{ t('nav_advice') }}</span>
    <h1 class="h-page">{{ t('ad_title') }}</h1>
    <p class="lede">{{ t('ad_sub') }}</p>

    <div class="seg" style="margin: 22px 0 18px">
      <button v-for="c in cfg.cities" :key="c.key" :class="{ on: city === c.key }" @click="city = c.key">{{ tl(c.name) }}</button>
    </div>

    <div class="grid g2" v-if="summary">
      <div class="card card-pad now" :style="{ '--accent': summary.aqi?.color }">
        <div class="row" style="gap: 18px">
          <AqiRing :value="summary.aqi?.value" :color="summary.aqi?.color" :size="110" />
          <div>
            <span class="eyebrow" style="color: var(--text-tertiary)">{{ t('now_in') }} {{ tl(summary.name) }}</span>
            <h2 style="font-size: 28px; margin-top: 6px" :style="{ color: summary.aqi?.color }">{{ tl(summary.aqi?.label) }}</h2>
            <p class="small muted" style="margin-top: 6px">PM2.5 {{ cfg.fmt('pm25', summary.values?.pm25) }} µg/m³ · PM10 {{ cfg.fmt('pm10', summary.values?.pm10) }} µg/m³ · {{ cfg.fmt('temperature', summary.values?.temperature) }} °C</p>
          </div>
        </div>
      </div>
      <div class="card card-pad" v-if="upcoming">
        <span class="eyebrow">{{ t('next_hours') }}</span>
        <p style="margin-top: 10px; font-size: 14px; line-height: 1.6">
          PM2.5 {{ t('max') }} <b>{{ cfg.fmt('pm25', upcoming.max) }} µg/m³</b> · <LevelBadge param="pm25" :value="upcoming.max" />
        </p>
        <p class="small muted" style="margin-top: 8px">{{ adviceFor('all', upcoming.level).text }}</p>
      </div>
    </div>

    <div class="grid g3 stagger" style="margin-top: 18px">
      <div v-for="a in audiences" :key="a" class="card card-pad aud lift" :class="{ on: aud === a }" @click="aud = a">
        <div class="row"><span class="ic"><AppIcon :icon="adviceFor(a, level).icon" :width="20" /></span><b>{{ adviceFor(a, level).label }}</b></div>
        <p>{{ adviceFor(a, level).text }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import AqiRing from '@/components/AqiRing.vue'
import LevelBadge from '@/components/LevelBadge.vue'
import { useConfigStore } from '@/stores/config'
import { adviceFor, t, tl } from '@/i18n'

const cfg = useConfigStore()
const city = ref('tirana')
const aud = ref('all')
const audiences = ['all', 'kids', 'old', 'sport', 'asthma']
const ov = ref(null)
const fc = ref(null)
const summary = computed(() => ov.value?.city_summaries.find((c) => c.key === city.value))
const level = computed(() => Math.max(0, summary.value?.aqi?.index ?? 1))
function aqiIndex(pm) {
  const bps = cfg.cfg?.aqi?.breakpoints || []
  const i = bps.findIndex((b) => pm <= b.pm_max)
  return i < 0 ? bps.length - 1 : i
}
const upcoming = computed(() => {
  const pts = (fc.value?.points || []).slice(0, 24)
  if (!pts.length) return null
  const max = Math.max(...pts.map((p) => p.v))
  return { max, level: aqiIndex(max) }
})
async function loadFc() { fc.value = await api.forecast({ city: city.value, param: 'pm25' }).catch(() => null) }
watch(city, loadFc)
onMounted(async () => { ov.value = await api.overview().catch(() => null); loadFc() })
</script>

<style scoped>
.now { position: relative; overflow: hidden; }
.now::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 5px; background: var(--accent); }
.aud { cursor: pointer; border: 1px solid var(--border-subtle); }
.aud.on { border-color: var(--green-300); background: var(--green-50); }
.aud p { font-size: 13.5px; line-height: 1.6; color: var(--text-secondary); margin-top: 10px; }
.ic { width: 36px; height: 36px; border-radius: 11px; background: var(--green-100); color: var(--green-600); display: flex; align-items: center; justify-content: center; }
</style>
