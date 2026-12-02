<template>
  <div>
    <span class="eyebrow"><AppIcon icon="solar:pulse-2-linear" :width="14" />{{ t('staff_area') }}</span>
    <h1 class="h-page" style="font-size: 26px">{{ t('st_system') }}</h1>

    <div class="grid g2" style="margin-top: 18px">
      <div v-for="c in components" :key="c.key" class="card card-pad lift">
        <div class="row">
          <i class="dot" :class="{ live: c.ok }" :style="{ background: c.ok ? '#22A65A' : '#D0342C' }"></i>
          <h3 class="sec-title">{{ c.key }}</h3>
          <div class="spacer"></div>
          <span class="small muted">{{ c.beat ? fmtAge(Date.now() / 1000 - c.beat.at) + ' ' + t('ago') : t('no_data') }}</span>
        </div>
        <div class="kv" v-if="c.beat">
          <div v-for="(v, k) in flat(c.beat)" :key="k"><span>{{ k }}</span><b class="mono">{{ v }}</b></div>
        </div>
        <p v-else class="small muted" style="margin-top: 10px">Not running or not reachable (no heartbeat in the last 90 s).</p>
      </div>
    </div>

    <div class="card card-pad" style="margin-top: 18px" v-if="models">
      <h3 class="sec-title">{{ t('st_aliases') }}</h3>
      <p class="sec-sub">config/ml/runtime.yaml → node_aliases</p>
      <div class="kv" style="margin-top: 10px">
        <div v-for="(v, k) in models.aliases" :key="k"><span>{{ k }}</span><b class="mono">{{ v }}</b></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import { t } from '@/i18n'
import { fmtAge } from '@/utils/format'

const status = ref({ components: {} })
const models = ref(null)
const components = computed(() => ['forecast-worker'].map((key) => {
  const beat = status.value.components[key]
  return { key, beat, ok: !!beat && Date.now() / 1000 - beat.at < 90 }
}))
function flat(obj, prefix = '') {
  const out = {}
  for (const [k, v] of Object.entries(obj)) {
    if (k === 'at') continue
    if (v && typeof v === 'object' && !Array.isArray(v)) Object.assign(out, flat(v, prefix + k + '.'))
    else out[prefix + k] = Array.isArray(v) ? v.join(', ') || '–' : k.endsWith('_at') && typeof v === 'number' ? new Date(v * 1000).toLocaleString() : String(v)
  }
  return out
}
async function load() {
  status.value = await api.staffStatus().catch(() => ({ components: {} }))
  models.value = await api.staffModels().catch(() => null)
}
let timer
onMounted(() => { load(); timer = setInterval(load, 10000) })
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.kv { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 18px; margin-top: 12px; }
.kv div { display: flex; justify-content: space-between; gap: 10px; font-size: 12px; padding: 5px 0; border-bottom: 1px dashed var(--border-subtle); }
.kv span { color: var(--text-tertiary); }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; text-align: right; word-break: break-all; }
</style>
