<template>
  <div class="login-wrap">
    <form class="card login fade-in" @submit.prevent="submit">
      <span class="lock"><AppIcon icon="solar:shield-keyhole-bold" :width="26" /></span>
      <h2>{{ t('login_t') }}</h2>
      <p class="small muted" style="margin: 6px 0 18px; line-height: 1.6">{{ t('login_b') }}</p>
      <label class="label">{{ t('username') }}</label>
      <input class="input" v-model="username" autocomplete="username" required />
      <label class="label" style="margin-top: 14px">{{ t('password') }}</label>
      <input class="input" type="password" v-model="password" autocomplete="current-password" required />
      <Transition name="slide"><p v-if="error" class="err">{{ t('login_err') }}</p></Transition>
      <button class="btn btn-primary" style="width: 100%; margin-top: 18px" :disabled="loading">
        <AppIcon :icon="loading ? 'solar:refresh-linear' : 'solar:login-2-linear'" :class="{ spin: loading }" :width="16" />{{ t('login_go') }}
      </button>
      <p class="small muted" style="text-align: center; margin-top: 12px">{{ t('login_note') }}</p>
    </form>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '@/components/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import { t } from '@/i18n'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const error = ref(false)
const loading = ref(false)

async function submit() {
  loading.value = true
  error.value = false
  try {
    await auth.login(username.value, password.value)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/staff') ? route.query.next : '/staff'
    router.push(next)
  } catch {
    error.value = true
  } finally { loading.value = false }
}
</script>

<style scoped>
.login-wrap { min-height: calc(100vh - 66px); display: flex; align-items: center; justify-content: center; padding: 40px 16px; background: radial-gradient(700px 360px at 50% 0%, var(--green-100), transparent 70%); }
.login { width: 100%; max-width: 400px; padding: 30px 30px 24px; }
.lock { width: 52px; height: 52px; border-radius: 16px; background: var(--green-100); color: var(--green-600); display: flex; align-items: center; justify-content: center; margin-bottom: 14px; animation: sc-pop 500ms both; }
.err { color: var(--red-500); font-size: 12.5px; margin-top: 12px; }
.slide-enter-active { animation: sc-fade 260ms both; }
</style>
