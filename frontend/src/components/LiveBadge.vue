<template>
  <span class="live-b" :class="{ on: live.connected }" :title="live.connected ? t('live_on') : t('live_off')">
    <i class="dot" :class="{ live: live.connected }"></i>{{ t('live') }}
  </span>
</template>

<script setup>
import { useLiveStore } from '@/stores/live'
import { t } from '@/i18n'
const live = useLiveStore()
</script>

<style scoped>
.live-b { display: inline-flex; align-items: center; gap: 6px; height: 24px; padding: 0 10px; border-radius: 100px; font-size: 10.5px; font-weight: 800; letter-spacing: .12em; background: var(--neutral-75); color: var(--text-tertiary); }
.live-b i { background: var(--neutral-400); }
.live-b.on { background: var(--green-100); color: var(--green-600); }
.live-b.on i { background: var(--green-400); }
</style>
