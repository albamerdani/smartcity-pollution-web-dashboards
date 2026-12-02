<template>
  <div ref="el" class="env-map"></div>
</template>

<script setup>
/* Leaflet + OpenStreetMap. Layers:
   - zones: GeoJSON cells coloured green/yellow/orange/red (from the API)
   - city rings: dashed outline of each city's zone radius
   - nodes: round markers coloured by the selected parameter's level; they
     flash when a live reading arrives over SSE. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import { useConfigStore } from '@/stores/config'
import { lang, t, tl } from '@/i18n'
import { fmtAge } from '@/utils/format'

const props = defineProps({
  state: { type: Object, default: null },
  param: { type: String, default: 'pm25' },
  city: { type: String, default: '*' },
  flashes: { type: Object, default: () => ({}) },
  showZones: { type: Boolean, default: true },
})
const emit = defineEmits(['select'])
const cfg = useConfigStore()
const el = ref(null)
let map, zoneLayer, nodeLayer, ringLayer
const markers = new Map()

function initMap() {
  map = L.map(el.value, { zoomControl: false, attributionControl: true, minZoom: 7, preferCanvas: false })
  L.control.zoom({ position: 'bottomright' }).addTo(map)
  L.tileLayer(cfg.map.tile_url || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: cfg.map.max_zoom || 18, attribution: cfg.map.attribution,
  }).addTo(map)
  ringLayer = L.layerGroup().addTo(map)
  zoneLayer = L.layerGroup().addTo(map)
  nodeLayer = L.layerGroup().addTo(map)
  for (const c of cfg.cities) {
    L.circle(c.center, { radius: c.zone_radius_m || 3500, color: '#063B2C', weight: 1.2, opacity: 0.35, dashArray: '5 6', fill: false, interactive: false }).addTo(ringLayer)
  }
  fit(false)
}

function fit(animate = true) {
  if (!map) return
  const c = cfg.city(props.city)
  if (c && animate) map.flyTo(c.center, c.zoom || 13, { duration: 1.1 })
  else if (c) map.setView(c.center, c.zoom || 13)          // first view: flyTo needs an existing view
  else map.fitBounds(L.latLngBounds(cfg.cities.map((x) => x.center)).pad(0.25), { animate })
}

function drawZones() {
  if (!zoneLayer) return
  const old = zoneLayer.getLayers()
  const fc = props.showZones ? props.state?.zones?.[props.param] : null
  if (fc && fc.features?.length) {
    const layer = L.geoJSON(fc, {
      interactive: false,
      style: (f) => ({ stroke: false, fillColor: f.properties.color, fillOpacity: 0, className: 'sc-zone' }),
    })
    layer.addTo(zoneLayer)
    // fade the new zones in, then drop the previous ones
    requestAnimationFrame(() => layer.eachLayer((l) => l.setStyle({ fillOpacity: l.feature.properties.opacity })))
  }
  setTimeout(() => old.forEach((l) => zoneLayer.removeLayer(l)), 450)
}

function popupHtml(n) {
  const p = cfg.param(props.param)
  const rows = cfg.publicParams.filter((x) => n.values?.[x.key] != null).map((x) =>
    `<div style="display:flex;justify-content:space-between;gap:16px;font-size:12px;padding:2px 0">
       <span style="color:#6E7B75">${tl(x.label)}</span>
       <b style="color:${n.levels?.[x.key]?.color || '#16251F'}">${cfg.fmt(x.key, n.values[x.key])} ${x.unit || ''}</b></div>`).join('')
  const age = n.forecast ? '' : n.age_seconds != null ? ` · ${fmtAge(n.age_seconds)} ${t('ago')}` : ` · ${t('no_data')}`
  return `<div style="min-width:210px">
    <div style="font-family:Geist,Inter;font-weight:600;font-size:14px">${tl(n.label)}</div>
    <div style="font-size:11px;color:#6E7B75;margin:2px 0 8px">${t('status_' + n.status)}${age}</div>
    ${rows || `<div style="font-size:12px;color:#6E7B75">${t('no_data')}</div>`}
    <div style="font-size:10.5px;color:#93A09A;margin-top:8px">${p ? tl(p.long) : ''}</div></div>`
}

function drawNodes() {
  if (!nodeLayer) return
  const seen = new Set()
  for (const n of props.state?.nodes || []) {
    if (n.lat == null || n.lng == null) continue
    seen.add(n.name)
    const v = n.values?.[props.param]
    const lvl = n.levels?.[props.param] || cfg.levelInfo(props.param, v)
    const size = v == null ? 18 : 30
    const cls = ['sc-marker', n.usable === false ? 'offline' : ''].join(' ')
    const html = `<div class="${cls}" style="width:${size}px;height:${size}px;background:${lvl.color}">${v == null ? '' : Math.round(v)}</div>`
    const icon = L.divIcon({ html, className: '', iconSize: [size, size], iconAnchor: [size / 2, size / 2] })
    let m = markers.get(n.name)
    if (!m) {
      m = L.marker([n.lat, n.lng], { icon, riseOnHover: true })
      m.on('click', () => emit('select', n.name))
      m.addTo(nodeLayer)
      markers.set(n.name, m)
    } else {
      m.setIcon(icon)
      m.setLatLng([n.lat, n.lng])
    }
    m.bindPopup(popupHtml(n), { closeButton: false, offset: [0, -8] })
  }
  for (const [name, m] of markers) if (!seen.has(name)) { nodeLayer.removeLayer(m); markers.delete(name) }
}

function flash(name) {
  const m = markers.get(name)
  const node = m?.getElement()?.querySelector('.sc-marker')
  if (!node) return
  node.classList.remove('flash')
  void node.offsetWidth
  node.classList.add('flash')
}

onMounted(() => { initMap(); drawZones(); drawNodes() })
onBeforeUnmount(() => { map?.remove(); map = null; markers.clear() })
watch(() => props.state, () => { drawZones(); drawNodes() })
watch(() => [props.param, props.showZones], () => { drawZones(); drawNodes() })
watch(() => props.city, () => fit(true))
watch(lang, drawNodes)
watch(() => props.flashes, (now, before) => {
  for (const name in now) if (!before || now[name] !== before[name]) flash(name)
})
defineExpose({ fit })
</script>

<style scoped>
.env-map { width: 100%; height: 100%; }
:deep(.sc-zone) { transition: fill-opacity 600ms ease, fill 600ms ease; }
</style>
