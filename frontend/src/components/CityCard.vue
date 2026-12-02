<template>
  <article class="city card lift" :style="{ '--accent': worstColor }" @click="$emit('open', city.key)">
    <div class="city-top">
      <div>
        <span class="eyebrow" style="color: var(--text-tertiary)">{{ t('now_in') }}</span>
        <h3>{{ tl(city.name) }}</h3>
        <p class="small muted">{{ city.reporting }} / {{ city.nodes }} {{ t('nodes') }} {{ t('reporting') }}</p>
      </div>
      <AqiRing :value="city.aqi?.value" :color="city.aqi?.color" />
    </div>
    <p class="aqi-label" :style="{ color: city.aqi?.color }">{{ tl(city.aqi?.label) }}</p>
    <div class="vals">
      <div v-for="k in keys" :key="k" class="val">
        <span class="vk"><i :style="{ background: city.levels?.[k]?.color }"></i>{{ tl(cfg.param(k)?.label) }}</span>
        <b class="num">{{ cfg.fmt(k, city.values?.[k]) }}<small>{{ cfg.param(k)?.unit }}</small></b>
      </div>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import AqiRing from './AqiRing.vue'
import { useConfigStore } from '@/stores/config'
import { t, tl } from '@/i18n'

const props = defineProps({ city: { type: Object, required: true } })
defineEmits(['open'])
const cfg = useConfigStore()
const keys = ['pm25', 'pm10', 'temperature', 'humidity']
const worstColor = computed(() => cfg.levels[props.city.worst]?.color || 'var(--green-400)')
</script>

<style scoped>
.city { padding: 18px 20px 16px; cursor: pointer; position: relative; overflow: hidden; }
.city::before { content: ''; position: absolute; left: 0; top: 0; right: 0; height: 4px; background: var(--accent); transition: background 400ms; }
.city-top { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
.city h3 { font-size: 22px; margin-top: 6px; }
.aqi-label { font-size: 12.5px; font-weight: 700; margin: 8px 0 12px; }
.vals { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px; border-top: 1px solid var(--border-subtle); padding-top: 12px; }
.vk { display: flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--text-tertiary); font-weight: 600; }
.vk i { width: 8px; height: 8px; border-radius: 50%; }
.val b { font-family: var(--font-display); font-size: 19px; display: block; margin-top: 2px; }
.val small { font-size: 11px; color: var(--text-tertiary); margin-left: 3px; font-weight: 500; }
</style>
