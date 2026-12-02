<template>
  <div class="legend">
    <div class="lg-h">
      <AppIcon :icon="p?.icon || 'mdi:circle'" :width="15" :style="{ color: p?.color }" />
      <b>{{ tl(p?.label) }}</b><span class="muted">{{ p?.unit }}</span>
    </div>
    <div v-for="b in bands" :key="b.key" class="lg-row">
      <i :style="{ background: b.color }"></i>
      <span>{{ b.range }}</span>
      <em>{{ tl(b.label) }}</em>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'
import { useConfigStore } from '@/stores/config'
import { tl } from '@/i18n'

const props = defineProps({ param: { type: String, required: true } })
const cfg = useConfigStore()
const p = computed(() => cfg.param(props.param))
const bands = computed(() => {
  const out = []
  let lo = null
  for (const b of p.value?.bands || []) {
    const lvl = cfg.levels[b.level] || {}
    const label = p.value?.level_labels?.[b.level] || lvl.label
    const range = lo == null ? `< ${b.max}` : b.max == null ? `≥ ${lo}` : `${lo} – ${b.max}`
    out.push({ key: `${b.level}-${b.max}`, color: lvl.color, label, range })
    lo = b.max
  }
  return out
})
</script>

<style scoped>
.legend { min-width: 178px; }
.lg-h { display: flex; align-items: center; gap: 7px; margin-bottom: 8px; font-size: 12px; }
.lg-h .muted { margin-left: auto; font-size: 11px; }
.lg-row { display: grid; grid-template-columns: 14px 76px 1fr; align-items: center; gap: 8px; font-size: 11.5px; padding: 2px 0; }
.lg-row i { width: 14px; height: 10px; border-radius: 3px; display: block; opacity: .85; }
.lg-row span { font-variant-numeric: tabular-nums; color: var(--text-secondary); font-weight: 600; }
.lg-row em { font-style: normal; color: var(--text-tertiary); }
</style>
