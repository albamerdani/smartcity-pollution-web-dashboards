<template>
  <div class="wrap page">
    <span class="eyebrow"><AppIcon icon="solar:leaf-linear" :width="14" />{{ t('nav_about') }}</span>
    <h1 class="h-page">{{ t('ab_title') }}</h1>
    <p class="lede">{{ t('ab_b') }}</p>

    <h2 class="sec-title" style="margin: 30px 0 12px; font-size: 20px">{{ t('ab_what') }}</h2>
    <div class="grid g4 stagger">
      <div v-for="p in cfg.publicParams" :key="p.key" class="card card-pad lift">
        <div class="row"><span class="pic" :style="{ background: p.color + '1f', color: p.color }"><AppIcon :icon="p.icon" :width="20" /></span>
          <div><b>{{ tl(p.label) }}</b><p class="small muted">{{ p.unit }}</p></div></div>
        <p class="small" style="margin-top: 10px; line-height: 1.55; color: var(--text-secondary)">{{ tl(p.long) }}</p>
      </div>
    </div>

    <h2 class="sec-title" style="margin: 30px 0 12px; font-size: 20px">{{ t('ab_how') }}</h2>
    <div class="grid g3 stagger">
      <div class="card card-pad" v-for="s in steps" :key="s.t">
        <span class="pic" style="background: var(--green-100); color: var(--green-600)"><AppIcon :icon="s.icon" :width="20" /></span>
        <h3 style="font-size: 16px; margin-top: 12px">{{ t(s.t) }}</h3>
        <p class="small" style="margin-top: 6px; line-height: 1.6; color: var(--text-secondary)">{{ t(s.b) }}</p>
      </div>
    </div>

    <div class="grid g2" style="margin-top: 18px">
      <div class="card card-pad">
        <h3 style="font-size: 16px">{{ t('ab_map') }}</h3>
        <p class="small" style="margin-top: 8px; line-height: 1.6; color: var(--text-secondary)">{{ t('ab_map_b') }}</p>
        <div class="row wrapx" style="margin-top: 12px; gap: 8px">
          <span v-for="(l, k) in levels" :key="k" class="lvl" :style="{ background: l.color }">{{ tl(l.label) }}</span>
        </div>
      </div>
      <div class="card card-pad">
        <h3 style="font-size: 16px">API</h3>
        <p class="small" style="margin-top: 8px; line-height: 1.6; color: var(--text-secondary)">{{ t('disclaimer') }}</p>
        <div class="row wrapx" style="margin-top: 12px">
          <a class="btn btn-ghost btn-sm" href="/api/docs/" target="_blank" rel="noopener"><AppIcon icon="solar:code-square-linear" :width="15" />OpenAPI</a>
          <a class="btn btn-ghost btn-sm" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener"><AppIcon icon="solar:map-linear" :width="15" />OpenStreetMap</a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import AppIcon from '@/components/AppIcon.vue'
import { useConfigStore } from '@/stores/config'
import { t, tl } from '@/i18n'

const cfg = useConfigStore()
const levels = computed(() => Object.fromEntries(Object.entries(cfg.levels).filter(([k]) => k !== 'nodata')))
const steps = [
  { icon: 'solar:cpu-bolt-linear', t: 'step1_t', b: 'step1_b' },
  { icon: 'solar:graph-up-linear', t: 'step2_t', b: 'step2_b' },
  { icon: 'solar:global-linear', t: 'step3_t', b: 'step3_b' },
]
</script>

<style scoped>
.pic { width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
</style>
