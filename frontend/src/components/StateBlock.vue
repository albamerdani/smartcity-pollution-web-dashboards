<template>
  <div v-if="loading" class="skeleton" :style="{ height: height + 'px' }"></div>
  <div v-else-if="error" class="state-err">
    <AppIcon icon="solar:cloud-cross-linear" :width="22" />
    <span>{{ t('error_load') }}</span>
    <button class="btn btn-ghost btn-sm" @click="$emit('retry')">{{ t('retry') }}</button>
  </div>
  <div v-else-if="empty" class="state-empty"><AppIcon icon="solar:leaf-linear" :width="20" />{{ emptyText || t('no_data') }}</div>
  <slot v-else />
</template>

<script setup>
import AppIcon from './AppIcon.vue'
import { t } from '@/i18n'
defineProps({ loading: Boolean, error: { type: [Object, String, Boolean], default: null }, empty: Boolean, emptyText: { type: String, default: '' }, height: { type: Number, default: 220 } })
defineEmits(['retry'])
</script>

<style scoped>
.state-err, .state-empty { display: flex; align-items: center; justify-content: center; gap: 10px; min-height: 140px; color: var(--text-tertiary); font-size: 13px; flex-wrap: wrap; text-align: center; padding: 12px; }
.state-err { color: var(--red-500); }
</style>
