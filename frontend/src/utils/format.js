/* Date/number formatting in Europe/Tirane, 24-hour clock.
   Day and month names come from our own tables (ported from the original
   engine) because not every browser ships Albanian locale data. */
import { lang } from '@/i18n'

const TZ = 'Europe/Tirane'
const MONTHS = {
  sq: ['jan', 'shk', 'mar', 'pri', 'maj', 'qer', 'korr', 'gush', 'sht', 'tet', 'nën', 'dhj'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
}
const DAYS = {
  sq: ['e diel', 'e hënë', 'e martë', 'e mërkurë', 'e enjte', 'e premte', 'e shtunë'],
  en: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
}

/** Wall-clock parts of a timestamp in Europe/Tirane. */
function parts(iso) {
  const p = {}
  new Intl.DateTimeFormat('en-GB', {
    timeZone: TZ, year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit',
    weekday: 'short', hourCycle: 'h23',
  }).formatToParts(new Date(iso)).forEach((x) => { p[x.type] = x.value })
  const wd = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(p.weekday)
  return { y: +p.year, m: +p.month - 1, d: +p.day, hh: p.hour, mm: p.minute, wd }
}
const L = () => (lang.value === 'en' ? 'en' : 'sq')

export function fmtTime(iso) {
  if (!iso) return '–'
  const p = parts(iso)
  return `${p.hh}:${p.mm}`
}
export function fmtDate(iso) {
  if (!iso) return '–'
  const p = parts(iso)
  return L() === 'en' ? `${MONTHS.en[p.m]} ${p.d}` : `${p.d} ${MONTHS.sq[p.m]}`
}
export function fmtDateTime(iso) {
  if (!iso) return '–'
  return `${fmtDate(iso)}, ${fmtTime(iso)}`
}
export function fmtDay(iso) {
  if (!iso) return '–'
  return DAYS[L()][parts(iso).wd]
}
export function fmtAge(seconds) {
  if (seconds == null || !Number.isFinite(seconds)) return '–'
  const en = L() === 'en'
  const s = Math.max(0, Math.round(seconds))
  if (s < 60) return `${s} ${en ? 'sec' : 'sek'}`
  const m = Math.round(s / 60)
  if (m < 60) return `${m} min`
  const h = Math.floor(m / 60)
  if (h < 48) return `${h} ${en ? 'h' : 'orë'}`
  return `${Math.floor(h / 24)} ${en ? 'days' : 'ditë'}`
}
export function ageFrom(iso) {
  return iso ? (Date.now() - new Date(iso).getTime()) / 1000 : null
}
export function fmtInt(n) {
  if (n == null) return '–'
  return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, L() === 'en' ? ',' : '.')
}
export function pct(x, d = 0) {
  return x == null || Number.isNaN(Number(x)) ? '–' : `${(Number(x) * 100).toFixed(d)}%`
}
