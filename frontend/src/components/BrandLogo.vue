<template>
  <span class="brand">
    <!-- geometric mark ported from the original engine (logoMark) -->
    <svg :width="size" :height="size" viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <g transform="rotate(128 20 20)" class="brand-rings">
        <circle cx="20" cy="20" r="16.4" :stroke="ink" stroke-opacity=".26" stroke-width="2" stroke-linecap="round" stroke-dasharray="80 23" />
        <circle cx="20" cy="20" r="9.7" :stroke="accent" stroke-opacity=".75" stroke-width="2.3" stroke-linecap="round" stroke-dasharray="47 14" />
      </g>
      <circle cx="20" cy="20" r="3.9" :fill="accent" />
    </svg>
    <span class="brand-txt">
      <span class="b1" :style="{ color: dark ? '#fff' : 'var(--text-primary)' }">Smart City</span>
      <span class="b2" :style="{ color: dark ? 'var(--leaf)' : 'var(--green-500)' }">POLLUTION</span>
    </span>
  </span>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({ size: { type: Number, default: 34 }, dark: { type: Boolean, default: false } })
const ink = computed(() => (props.dark ? '#FFFFFF' : '#063B2C'))
const accent = computed(() => (props.dark ? '#8EE4B8' : '#138760'))
</script>

<style scoped>
.brand { display: inline-flex; align-items: center; gap: 11px; }
.brand-rings { transform-origin: 20px 20px; transition: transform 900ms cubic-bezier(.32,.72,0,1); }
.brand:hover .brand-rings { transform: rotate(308deg); }
.brand-txt { display: flex; flex-direction: column; line-height: 1; }
.b1 { font-family: var(--font-display); font-weight: 600; font-size: 15px; letter-spacing: -.03em; }
.b2 { font-size: 9px; font-weight: 700; letter-spacing: .22em; margin-top: 4px; }
</style>
