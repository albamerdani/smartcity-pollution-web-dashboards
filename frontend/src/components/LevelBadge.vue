<template>
  <span class="lvl" :style="{ background: info.color }">{{ tl(info.label) }}</span>
</template>

<script setup>
import { computed } from 'vue'
import { useConfigStore } from '@/stores/config'
import { tl } from '@/i18n'

const props = defineProps({ param: { type: String, required: true }, value: { type: Number, default: null }, level: { type: Object, default: null } })
const cfg = useConfigStore()
const info = computed(() => props.level || cfg.levelInfo(props.param, props.value))
</script>
