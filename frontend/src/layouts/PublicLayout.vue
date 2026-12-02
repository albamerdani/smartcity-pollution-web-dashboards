<template>
  <div class="pub">
    <header class="nav" :class="{ up: scrolled }">
      <div class="nav-in wrap">
        <RouterLink to="/" class="brand-link"><BrandLogo /></RouterLink>
        <nav class="links" :class="{ open: menu }">
          <RouterLink v-for="l in links" :key="l.to" :to="l.to" class="link" @click="menu = false">
            <AppIcon :icon="l.icon" :width="16" />{{ t(l.key) }}
          </RouterLink>
        </nav>
        <div class="right">
          <LiveBadge class="hide-sm" />
          <div class="lang" role="group" :aria-label="t('lang_label')">
            <button :class="{ on: lang === 'sq' }" @click="setLang('sq')">SQ</button>
            <button :class="{ on: lang === 'en' }" @click="setLang('en')">EN</button>
          </div>
          <RouterLink :to="auth.isAuthenticated ? '/staff' : '/staff/login'" class="btn btn-ghost btn-sm">
            <AppIcon icon="solar:shield-user-linear" :width="15" /><span class="hide-sm">{{ auth.isAuthenticated ? t('staff_area') : t('staff_login') }}</span>
          </RouterLink>
          <button class="burger" aria-label="Menu" @click="menu = !menu"><AppIcon icon="solar:hamburger-menu-linear" :width="20" /></button>
        </div>
      </div>
    </header>
    <main><RouterView v-slot="{ Component }"><Transition name="route" mode="out-in"><component :is="Component" /></Transition></RouterView></main>
    <footer class="foot">
      <div class="wrap foot-in">
        <div>
          <BrandLogo dark />
          <p class="foot-b">{{ t('ab_b') }}</p>
        </div>
        <div>
          <h4>{{ t('nav_map') }}</h4>
          <RouterLink v-for="l in links" :key="l.to" :to="l.to">{{ t(l.key) }}</RouterLink>
        </div>
        <div>
          <h4>API</h4>
          <a href="/api/docs/" target="_blank" rel="noopener">OpenAPI · Swagger</a>
          <a href="/api/redoc/" target="_blank" rel="noopener">ReDoc</a>
          <span class="muted-d">Map data © OpenStreetMap contributors</span>
        </div>
      </div>
    </footer>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import BrandLogo from '@/components/BrandLogo.vue'
import AppIcon from '@/components/AppIcon.vue'
import LiveBadge from '@/components/LiveBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { lang, setLang, t } from '@/i18n'

const auth = useAuthStore()
const menu = ref(false)
const scrolled = ref(false)
const links = [
  { to: '/', key: 'nav_home', icon: 'solar:home-smile-linear' },
  { to: '/map', key: 'nav_map', icon: 'solar:map-point-wave-linear' },
  { to: '/dashboards', key: 'nav_dash', icon: 'solar:chart-2-linear' },
  { to: '/forecast', key: 'nav_forecast', icon: 'solar:graph-up-linear' },
  { to: '/advice', key: 'nav_advice', icon: 'solar:health-linear' },
  { to: '/about', key: 'nav_about', icon: 'solar:leaf-linear' },
]
const onScroll = () => { scrolled.value = window.scrollY > 8 }
onMounted(() => window.addEventListener('scroll', onScroll, { passive: true }))
onUnmounted(() => window.removeEventListener('scroll', onScroll))
</script>

<style scoped>
.nav { position: sticky; top: 0; z-index: 1000; background: rgba(255,255,255,.86); backdrop-filter: blur(10px); border-bottom: 1px solid var(--border-subtle); transition: box-shadow 200ms; }
.nav.up { box-shadow: 0 2px 18px rgba(6,59,44,.08); }
.nav-in { height: 66px; display: flex; align-items: center; gap: 24px; }
.links { display: flex; gap: 4px; }
.link { display: inline-flex; align-items: center; gap: 6px; padding: 8px 11px; border-radius: 9px; font-size: 13.5px; font-weight: 500; color: var(--text-secondary); transition: all 160ms; }
.link:hover { color: var(--green-600); background: var(--green-50); }
.link.router-link-exact-active { color: var(--green-700); background: var(--green-100); font-weight: 600; }
.right { margin-left: auto; display: flex; align-items: center; gap: 10px; }
.lang { display: flex; border: 1px solid var(--border-default); border-radius: 9px; overflow: hidden; background: #fff; }
.lang button { border: none; background: transparent; padding: 0 10px; height: 32px; font-size: 11.5px; font-weight: 700; letter-spacing: .04em; color: var(--text-tertiary); cursor: pointer; transition: all 160ms; }
.lang button.on { background: var(--green-500); color: #fff; }
.burger { display: none; width: 38px; height: 38px; border-radius: 9px; border: 1px solid var(--border-default); background: #fff; align-items: center; justify-content: center; cursor: pointer; }
.foot { background: var(--green-900); color: rgba(255,255,255,.75); margin-top: 20px; position: relative; overflow: hidden; }
.foot::before { content: ''; position: absolute; inset: 0; background: radial-gradient(600px 260px at 85% 0%, rgba(92,203,152,.18), transparent 70%); pointer-events: none; }
.foot-in { display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 40px; padding-top: 46px; padding-bottom: 46px; position: relative; }
.foot-b { font-size: 13px; line-height: 1.65; margin-top: 16px; max-width: 520px; }
.foot h4 { color: #fff; font-size: 13px; margin-bottom: 12px; }
.foot a, .muted-d { display: block; color: rgba(255,255,255,.7); font-size: 13px; padding: 4px 0; }
.foot a:hover { color: var(--leaf); }
.muted-d { color: rgba(255,255,255,.45); font-size: 11.5px; }
@media (max-width: 1080px) {
  .links { display: none; position: absolute; top: 66px; left: 0; right: 0; background: #fff; flex-direction: column; padding: 10px 16px 16px; border-bottom: 1px solid var(--border-subtle); box-shadow: var(--shadow-md); }
  .links.open { display: flex; animation: sc-fade 260ms both; }
  .burger { display: flex; }
}
@media (max-width: 760px) { .hide-sm { display: none; } .foot-in { grid-template-columns: 1fr; } }
</style>
