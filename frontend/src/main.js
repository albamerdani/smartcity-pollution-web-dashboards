import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { addCollection } from '@iconify/vue'
import iconSets from './icons/icons.json'
import 'leaflet/dist/leaflet.css'
import './styles/base.css'

import App from './App.vue'
import router from './router'
import { useConfigStore } from './stores/config'
import { useLiveStore } from './stores/live'

/* Boot: load the shared configuration (cities, parameters, colour bands,
   time windows) from the backend first — every view depends on it — then
   open the live SSE stream and mount. */
// Icons are bundled (scripts/build-icons.mjs) — no runtime download needed.
iconSets.forEach((set) => addCollection(set))

/* While the API is not answering (backend still migrating/seeding, restarting,
   or nginx unable to reach it) keep retrying instead of giving up, show the
   reason, and continue automatically as soon as it answers. */
function describe(e) {
  const status = e?.response?.status
  if (status === 502 || status === 503 || status === 504) {
    return `HTTP ${status}: nginx nuk arrin backend-in · nginx cannot reach the backend (still starting?)`
  }
  if (status === 400) return 'HTTP 400: kontrolloni DJANGO_ALLOWED_HOSTS · check DJANGO_ALLOWED_HOSTS in .env'
  if (status) return `HTTP ${status}`
  return e?.message || 'network error'
}

function showWaiting(attempt, reason) {
  const el = document.getElementById('app')
  el.innerHTML = '<div style="min-height:100vh;display:flex;align-items:center;justify-content:center;background:#063B2C;'
    + 'color:#E5F7EE;font-family:Inter,system-ui,sans-serif;padding:24px">'
    + '<div style="max-width:560px;text-align:center">'
    + '<div style="width:34px;height:34px;margin:0 auto 18px;border:3px solid rgba(142,228,184,.25);border-top-color:#8EE4B8;'
    + 'border-radius:50%;animation:bootspin .8s linear infinite"></div>'
    + '<div style="font-size:15px;font-weight:600">Shërbimi po niset… · The service is starting…</div>'
    + '<div style="font-size:12.5px;opacity:.75;margin-top:10px;line-height:1.6">'
    + 'Faqja do të hapet vetë sapo API të përgjigjet · The page opens by itself as soon as the API answers.</div>'
    + `<div style="font-size:11.5px;opacity:.55;margin-top:14px;font-family:ui-monospace,monospace">#${attempt} · ${reason}</div>`
    + '<div style="font-size:11.5px;opacity:.55;margin-top:6px">/health/ready/</div>'
    + '</div></div>'
}

async function boot() {
  const app = createApp(App)
  app.use(createPinia())
  const cfg = useConfigStore()
  for (let attempt = 1; ; attempt++) {
    try { await cfg.load(); break } catch (e) {
      const reason = describe(e)
      console.warn('[boot] config not available:', reason)
      if (attempt >= 2) showWaiting(attempt, reason)
      await new Promise((r) => setTimeout(r, Math.min(15000, 1500 * attempt)))
    }
  }
  app.use(router)
  useLiveStore().start()
  app.mount('#app')
}

boot()
