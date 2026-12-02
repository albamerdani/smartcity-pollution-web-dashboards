/* Front-end configuration served by the backend from config/*.yaml:
   cities, parameters (labels, units, colour bands), levels, time windows. */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '@/api/endpoints'

export const useConfigStore = defineStore('config', () => {
  const cfg = ref(null)
  const error = ref(null)

  async function load() {
    try {
      cfg.value = await api.config()
      error.value = null
    } catch (e) {
      error.value = e
      throw e
    }
  }

  const cities = computed(() => cfg.value?.cities || [])
  const params = computed(() => cfg.value?.parameters || {})
  const publicParams = computed(() => Object.values(params.value).filter((p) => p.public))
  const zoneParams = computed(() => Object.values(params.value).filter((p) => p.zones))
  const forecastParams = computed(() => Object.values(params.value).filter((p) => p.forecast))
  const levels = computed(() => cfg.value?.levels || {})
  const windows = computed(() => cfg.value?.time_windows || [])
  const horizons = computed(() => cfg.value?.forecast_horizons || [1, 3, 6, 12, 24, 48, 72])
  const map = computed(() => cfg.value?.map || {})

  const city = (key) => cities.value.find((c) => c.key === key)
  const param = (key) => params.value[key]

  /** level key for a value, same rule as the backend (first band with value < max). */
  function levelFor(paramKey, value) {
    const p = params.value[paramKey]
    if (!p || value == null || !Number.isFinite(value)) return 'nodata'
    for (const b of p.bands || []) if (b.max == null || value < b.max) return b.level
    return 'nodata'
  }
  function levelInfo(paramKey, value) {
    const key = levelFor(paramKey, value)
    const base = levels.value[key] || { color: '#9AA3A0', label: { sq: '-', en: '-' } }
    const override = params.value[paramKey]?.level_labels?.[key]
    return { key, color: base.color, label: override || base.label }
  }
  function fmt(paramKey, v) {
    if (v == null || !Number.isFinite(Number(v))) return '–'
    const dec = params.value[paramKey]?.decimals ?? 1
    return Number(v).toFixed(dec)
  }

  return { cfg, error, load, cities, params, publicParams, zoneParams, forecastParams, levels, windows,
           horizons, map, city, param, levelFor, levelInfo, fmt }
})
