/* Staff authentication (JWT from /api/v1/auth/login/), adapted from the original store. */
import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { api } from '@/api/endpoints'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref(localStorage.getItem('access_token'))
  const user = ref(JSON.parse(localStorage.getItem('staff_user') || 'null'))
  const isAuthenticated = computed(() => !!accessToken.value && !!user.value?.is_staff)

  async function login(username, password) {
    const data = await api.login(username, password)
    accessToken.value = data.access
    user.value = data.user
    localStorage.setItem('access_token', data.access)
    localStorage.setItem('refresh_token', data.refresh)
    localStorage.setItem('staff_user', JSON.stringify(data.user))
  }

  function logout() {
    accessToken.value = null
    user.value = null
    ;['access_token', 'refresh_token', 'staff_user'].forEach((k) => localStorage.removeItem(k))
  }

  window.addEventListener('auth:expired', logout)
  return { accessToken, user, isAuthenticated, login, logout }
})
