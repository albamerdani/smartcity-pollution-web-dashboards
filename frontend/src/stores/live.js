/* Real-time readings over Server-Sent Events (/api/v1/live/stream/).
   The backend relays new database rows (polled by the forecast worker); views subscribe
   with onEvent() to refresh themselves. EventSource reconnects on its own;
   while disconnected, views fall back to periodic polling. */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/api/endpoints'

export const useLiveStore = defineStore('live', () => {
  const connected = ref(false)
  const latest = ref({})          // node -> newest reading
  const feed = ref([])            // newest first, capped
  const lastForecast = ref(null)
  const flashes = ref({})         // node -> timestamp of last update (for animations)
  let source = null
  const listeners = new Set()

  function emit(type, data) { listeners.forEach((fn) => { try { fn(type, data) } catch (e) { console.warn(e) } }) }

  function onMeasurement(data) {
    latest.value = { ...latest.value, [data.node]: data }
    flashes.value = { ...flashes.value, [data.node]: Date.now() }
    feed.value = [data, ...feed.value.filter((f) => !(f.node === data.node && f.measured_at === data.measured_at))].slice(0, 30)
  }

  function start() {
    if (source || typeof EventSource === 'undefined') return
    api.liveLatest().then((d) => { latest.value = { ...d.nodes, ...latest.value } }).catch(() => {})
    source = new EventSource('/api/v1/live/stream/')
    source.addEventListener('hello', () => { connected.value = true })
    source.addEventListener('measurement', (e) => {
      const msg = JSON.parse(e.data)
      onMeasurement(msg.data)
      emit('measurement', msg.data)
    })
    source.addEventListener('forecast', (e) => {
      lastForecast.value = JSON.parse(e.data).data
      emit('forecast', lastForecast.value)
    })
    source.addEventListener('model', (e) => emit('model', JSON.parse(e.data).data))
    source.onerror = () => { connected.value = false }
    source.onopen = () => { connected.value = true }
  }

  function onEvent(fn) {
    listeners.add(fn)
    return () => listeners.delete(fn)
  }

  return { connected, latest, feed, lastForecast, flashes, start, onEvent }
})
