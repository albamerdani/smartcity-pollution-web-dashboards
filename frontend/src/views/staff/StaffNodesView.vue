<template>
  <div>
    <span class="eyebrow"><AppIcon icon="solar:server-square-linear" :width="14" />{{ t('staff_area') }}</span>
    <h1 class="h-page" style="font-size: 26px">{{ t('st_nodes') }}</h1>

    <div class="grid g4 stagger" style="margin: 18px 0">
      <div v-for="s in statusCards" :key="s.key" class="card card-pad">
        <p class="label">{{ t('status_' + s.key) }}</p>
        <b class="big num" :style="{ color: s.color }"><CountUp :value="s.n" /></b>
      </div>
    </div>

    <div class="card card-pad">
      <StateBlock :loading="!nodes" :height="260">
        <div class="tbl-wrap">
          <table class="tbl">
            <thead><tr><th>{{ t('node') }}</th><th>{{ t('city') }}</th><th>Status</th><th>{{ t('st_last_seen') }}</th>
              <th>{{ t('st_completeness') }}</th><th>{{ t('st_failed_payloads') }}</th><th>{{ t('st_script') }}</th><th>Tech</th></tr></thead>
            <tbody>
              <tr v-for="n in nodes" :key="n.name" class="click" @click="router.push(`/staff/nodes/${encodeURIComponent(n.name)}`)">
                <td><b>{{ tl(n.label) }}</b><br /><span class="small muted mono">{{ n.name }}</span></td>
                <td>{{ tl(cfg.city(n.city)?.name) || '–' }}</td>
                <td><span class="row" style="gap: 6px"><i class="dot" :class="{ live: n.status === 'online' }" :style="{ background: statusColor(n.status) }"></i>{{ t('status_' + n.status) }}</span></td>
                <td class="num small">{{ n.age_seconds != null ? fmtAge(n.age_seconds) + ' ' + t('ago') : '–' }}</td>
                <td style="min-width: 150px">
                  <div class="row" style="gap: 8px"><div class="bar" style="flex: 1"><i :style="{ width: pct(n.completeness), background: compColor(n.completeness) }"></i></div>
                    <span class="num small">{{ pct(n.completeness) }}</span></div>
                  <span class="small muted num">{{ n.readings }} / {{ n.expected }}</span>
                </td>
                <td class="num"><span :style="{ color: n.failed_payloads ? 'var(--red-500)' : '' }">{{ n.failed_payloads }}</span><span class="muted small"> / {{ n.warning_payloads }} ⚠</span></td>
                <td class="small mono">{{ n.script_version || '–' }}</td>
                <td class="small">{{ n.technology === 'lorawan' ? 'LoRaWAN' : 'Raspberry Pi' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </StateBlock>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api/endpoints'
import AppIcon from '@/components/AppIcon.vue'
import CountUp from '@/components/CountUp.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useConfigStore } from '@/stores/config'
import { t, tl } from '@/i18n'
import { fmtAge, pct } from '@/utils/format'

const cfg = useConfigStore()
const router = useRouter()
const nodes = ref(null)
const statusColor = (s) => ({ online: '#22A65A', delayed: '#E8C031', offline: '#D0342C' }[s] || '#9AA3A0')
const compColor = (c) => (c == null ? '#9AA3A0' : c > 0.9 ? '#22A65A' : c > 0.6 ? '#E8C031' : '#D0342C')
const statusCards = computed(() => ['online', 'delayed', 'offline', 'nodata'].map((key) => ({ key, color: statusColor(key), n: (nodes.value || []).filter((n) => n.status === key).length })))
async function load() { nodes.value = (await api.staffNodes()).nodes }
let timer
onMounted(() => { load(); timer = setInterval(load, 30000) })
onUnmounted(() => clearInterval(timer))
</script>

<style scoped>
.big { font-family: var(--font-display); font-size: 32px; font-weight: 600; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
</style>
