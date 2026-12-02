/* Axios client for the Django REST API (/api/v1). Staff requests carry the
   JWT access token; a 401 transparently refreshes it once (pattern from the
   original front-end). Public dashboards need no token. */
import axios from 'axios'

const client = axios.create({ baseURL: '/api/v1', timeout: 30000 })

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshing = null
client.interceptors.response.use(
  (response) => response,
  async (error) => {
    const { config, response } = error
    const refresh = localStorage.getItem('refresh_token')
    if (response?.status !== 401 || config._retried || !refresh || config.url.includes('auth/')) {
      return Promise.reject(error)
    }
    config._retried = true
    refreshing ??= axios.post('/api/v1/auth/refresh/', { refresh })
      .then((res) => {
        localStorage.setItem('access_token', res.data.access)
        if (res.data.refresh) localStorage.setItem('refresh_token', res.data.refresh)
        return res.data.access
      })
      .finally(() => { refreshing = null })
    try {
      config.headers.Authorization = `Bearer ${await refreshing}`
      return client(config)
    } catch {
      ;['access_token', 'refresh_token', 'staff_user'].forEach((k) => localStorage.removeItem(k))
      window.dispatchEvent(new Event('auth:expired'))
      return Promise.reject(error)
    }
  },
)

export default client
