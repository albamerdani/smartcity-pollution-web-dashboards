<template>
  <div class="staff">
    <aside class="side" :class="{ open }">
      <div class="side-top"><BrandLogo dark :size="30" /></div>
      <p class="side-lbl">{{ t('staff_area') }}</p>
      <RouterLink v-for="l in links" :key="l.to" :to="l.to" class="s-link" @click="open = false">
        <AppIcon :icon="l.icon" :width="18" />{{ t(l.key) }}
      </RouterLink>
      <div class="side-foot">
        <div class="who"><AppIcon icon="solar:user-circle-linear" :width="18" />{{ auth.user?.username }}</div>
        <RouterLink to="/" class="s-link small-l"><AppIcon icon="solar:arrow-left-linear" :width="16" />{{ t('back_public') }}</RouterLink>
        <button class="s-link small-l" @click="logout"><AppIcon icon="solar:logout-2-linear" :width="16" />{{ t('logout') }}</button>
      </div>
    </aside>
    <div class="main">
      <header class="bar">
        <button class="burger" @click="open = !open"><AppIcon icon="solar:hamburger-menu-linear" :width="20" /></button>
        <LiveBadge />
        <div class="spacer"></div>
        <div class="lang">
          <button :class="{ on: lang === 'sq' }" @click="setLang('sq')">SQ</button>
          <button :class="{ on: lang === 'en' }" @click="setLang('en')">EN</button>
        </div>
      </header>
      <div class="content"><RouterView v-slot="{ Component }"><Transition name="route" mode="out-in"><component :is="Component" /></Transition></RouterView></div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import BrandLogo from '@/components/BrandLogo.vue'
import AppIcon from '@/components/AppIcon.vue'
import LiveBadge from '@/components/LiveBadge.vue'
import { useAuthStore } from '@/stores/auth'
import { lang, setLang, t } from '@/i18n'

const auth = useAuthStore()
const router = useRouter()
const open = ref(false)
const links = [
  { to: '/staff/forecasts', key: 'st_forecasts', icon: 'solar:cpu-bolt-linear' },
  { to: '/staff/nodes', key: 'st_nodes', icon: 'solar:server-square-linear' },
  { to: '/staff/system', key: 'st_system', icon: 'solar:pulse-2-linear' },
]
function logout() { auth.logout(); router.push('/') }
</script>

<style scoped>
.staff { display: flex; min-height: 100vh; background: var(--surface-page); }
.side { width: 240px; flex-shrink: 0; background: linear-gradient(180deg, var(--green-800), var(--green-950)); color: #fff; padding: 20px 14px; display: flex; flex-direction: column; position: sticky; top: 0; height: 100vh; }
.side-top { padding: 4px 8px 22px; }
.side-lbl { font-size: 10.5px; font-weight: 700; letter-spacing: .14em; color: rgba(255,255,255,.45); padding: 0 10px 8px; text-transform: uppercase; }
.s-link { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 10px; color: rgba(255,255,255,.75); font-size: 13.5px; font-weight: 500; background: none; border: none; cursor: pointer; width: 100%; text-align: left; transition: all 160ms; }
.s-link:hover { background: rgba(255,255,255,.07); color: #fff; }
.s-link.router-link-active { background: rgba(142,228,184,.16); color: var(--leaf); font-weight: 600; }
.side-foot { margin-top: auto; border-top: 1px solid rgba(255,255,255,.1); padding-top: 12px; }
.who { display: flex; align-items: center; gap: 8px; padding: 6px 12px 10px; font-size: 13px; color: #fff; }
.small-l { font-size: 12.5px; padding: 8px 12px; }
.main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.bar { height: 58px; display: flex; align-items: center; gap: 12px; padding: 0 24px; background: #fff; border-bottom: 1px solid var(--border-subtle); position: sticky; top: 0; z-index: 50; }
.content { padding: 24px; }
.lang { display: flex; border: 1px solid var(--border-default); border-radius: 9px; overflow: hidden; }
.lang button { border: none; background: transparent; padding: 0 10px; height: 30px; font-size: 11.5px; font-weight: 700; color: var(--text-tertiary); cursor: pointer; }
.lang button.on { background: var(--green-500); color: #fff; }
.burger { display: none; width: 36px; height: 36px; border-radius: 9px; border: 1px solid var(--border-default); background: #fff; align-items: center; justify-content: center; cursor: pointer; }
@media (max-width: 960px) {
  .side { position: fixed; z-index: 1200; transform: translateX(-100%); transition: transform 240ms; }
  .side.open { transform: none; box-shadow: var(--shadow-lg); }
  .burger { display: flex; }
  .content { padding: 16px; }
}
</style>
