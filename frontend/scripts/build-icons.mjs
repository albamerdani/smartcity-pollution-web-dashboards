/* Bundle the icons the app uses, so nothing is fetched from api.iconify.design
   at runtime (works on VMs / networks without internet access).
   Run after adding an icon:  npm run icons   (writes src/icons/icons.json) */
import { readFileSync, readdirSync, statSync, writeFileSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { getIcons } from '@iconify/utils'

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const files = []
const walk = (d) => readdirSync(d).forEach((f) => { const p = join(d, f); statSync(p).isDirectory() ? walk(p) : files.push(p) })
walk(join(root, 'src'))
const thresholds = join(root, '..', 'config', 'thresholds.yaml')
if (existsSync(thresholds)) files.push(thresholds)

const names = { solar: new Set(), mdi: new Set() }
for (const f of files) {
  if (!/\.(vue|js|yaml)$/.test(f) || f.endsWith('icons.json')) continue
  for (const m of readFileSync(f, 'utf8').matchAll(/\b(solar|mdi):([a-z0-9-]+)/g)) names[m[1]].add(m[2])
}
const out = []
for (const [prefix, set] of Object.entries(names)) {
  const collection = JSON.parse(readFileSync(join(root, 'node_modules', '@iconify-json', prefix, 'icons.json'), 'utf8'))
  const subset = getIcons(collection, [...set].sort())
  const missing = [...set].filter((n) => !subset?.icons?.[n] && !subset?.aliases?.[n])
  if (missing.length) console.warn(`missing ${prefix} icons:`, missing.join(', '))
  out.push(subset)
}
writeFileSync(join(root, 'src', 'icons', 'icons.json'), JSON.stringify(out))
console.log('bundled', out.map((c) => `${c.prefix}: ${Object.keys(c.icons).length}`).join(', '))
