/* Tiny bilingual layer (Albanian default, English). Language persists in
   localStorage and drives <html lang>. `tl()` picks from {sq, en} objects
   returned by the API (city names, parameter labels, level labels). */
import { ref } from 'vue'
import { MESSAGES } from './messages.js'
import { ADVICE } from './advice.js'

const KEY = 'smartcity.lang'
const initial = (() => { try { return localStorage.getItem(KEY) || 'sq' } catch { return 'sq' } })()
export const lang = ref(initial === 'en' ? 'en' : 'sq')
document.documentElement.lang = lang.value

export function setLang(l) {
  lang.value = l === 'en' ? 'en' : 'sq'
  document.documentElement.lang = lang.value
  try { localStorage.setItem(KEY, lang.value) } catch { /* private mode */ }
}

export function t(key, vars) {
  const entry = MESSAGES[key]
  let s = entry ? entry[lang.value === 'en' ? 1 : 0] : key
  if (vars) for (const k in vars) s = s.replace(`{${k}}`, vars[k])
  return s
}

export function tl(obj, fallback = '') {
  if (obj == null) return fallback
  if (typeof obj === 'string') return obj
  return obj[lang.value] ?? obj.sq ?? obj.en ?? fallback
}

export function adviceFor(audience, level) {
  const a = ADVICE[audience] || ADVICE.all
  const i = Math.max(0, Math.min(4, level == null ? 1 : level))
  const idx = lang.value === 'en' ? 1 : 0
  return { label: a.label[idx], icon: a.icon, text: a.txt[i][idx] }
}

export function useI18n() {
  return { lang, setLang, t, tl, adviceFor }
}
