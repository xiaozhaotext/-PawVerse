import { createApp, h } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory, RouterView } from 'vue-router'
import Admin from './pages/Admin.vue'
import Leads from './pages/AdminMemorialLeads.vue'
import OperationsLogin from './pages/OperationsLogin.vue'
import { useSession } from './stores/session'
import './styles/main.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/admin/login', component: OperationsLogin },
    { path: '/admin', component: Admin },
    { path: '/admin/memorial-leads', component: Leads }
  ]
})
router.beforeEach(async to => {
  if (to.path === '/admin/login') return
  const session = useSession()
  if (!session.loaded) await session.refresh()
  if (!session.user) return '/admin/login'
  const response = await fetch('/api/admin/me')
  if (response.status === 403) {
    const status = await fetch('/api/admin/bootstrap-status')
    if (to.path === '/admin' && status.ok && !(await status.json()).initialized) return
  }
  if (!response.ok) return '/admin/login'
})
createApp({ render: () => h(RouterView) }).use(createPinia()).use(router).mount('#app')
