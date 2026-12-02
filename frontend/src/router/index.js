import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import PublicLayout from '@/layouts/PublicLayout.vue'

const routes = [
  {
    path: '/',
    component: PublicLayout,
    children: [
      { path: '', name: 'home', component: () => import('@/views/public/HomeView.vue'), meta: { title: ['Ballina', 'Home'] } },
      { path: 'map', name: 'map', component: () => import('@/views/public/MapView.vue'), meta: { title: ['Harta', 'Map'] } },
      { path: 'dashboards', name: 'dashboards', component: () => import('@/views/public/DashboardsView.vue'), meta: { title: ['Panelet', 'Dashboards'] } },
      { path: 'forecast', name: 'forecast', component: () => import('@/views/public/ForecastView.vue'), meta: { title: ['Parashikimi', 'Forecast'] } },
      { path: 'advice', name: 'advice', component: () => import('@/views/public/AdviceView.vue'), meta: { title: ['Këshilla', 'Advice'] } },
      { path: 'about', name: 'about', component: () => import('@/views/public/AboutView.vue'), meta: { title: ['Projekti', 'Project'] } },
      { path: 'staff/login', name: 'staff-login', component: () => import('@/views/staff/StaffLoginView.vue'), meta: { title: ['Hyrje', 'Sign in'] } },
    ],
  },
  {
    path: '/staff',
    component: () => import('@/layouts/StaffLayout.vue'),
    meta: { requiresStaff: true },
    children: [
      { path: '', redirect: '/staff/forecasts' },
      { path: 'forecasts', name: 'staff-forecasts', component: () => import('@/views/staff/StaffForecastsView.vue'), meta: { title: ['Parashikimet ML', 'ML forecasts'] } },
      { path: 'nodes', name: 'staff-nodes', component: () => import('@/views/staff/StaffNodesView.vue'), meta: { title: ['Nyjet', 'Nodes'] } },
      { path: 'nodes/:name', name: 'staff-node', component: () => import('@/views/staff/StaffNodeView.vue'), props: true, meta: { title: ['Nyja', 'Node'] } },
      { path: 'system', name: 'staff-system', component: () => import('@/views/staff/StaffSystemView.vue'), meta: { title: ['Sistemi', 'System'] } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: (to, from, saved) => saved || { top: 0 },
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.matched.some((r) => r.meta.requiresStaff) && !auth.isAuthenticated) {
    return { name: 'staff-login', query: { next: to.fullPath } }
  }
})

router.afterEach((to) => {
  const lang = document.documentElement.lang === 'en' ? 1 : 0
  const title = to.meta?.title?.[lang]
  document.title = title ? `${title} · Smart City Pollution` : 'Smart City Pollution'
})

export default router
