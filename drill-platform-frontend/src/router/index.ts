import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue')
    },
    {
      path: '/bigscreen/:id',
      name: 'drill-bigscreen',
      meta: { title: '网络安全实战应急演练指挥大屏' },
      component: () => import('@/views/DrillBigScreenView.vue')
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      redirect: '/scenarios',
      children: [
        {
          path: 'scenarios',
          name: 'scenarios',
          meta: { title: '六大演练场景库' },
          component: () => import('@/views/ScenariosView.vue')
        },
        {
          path: 'scenarios/category/:catKey',
          name: 'category-workspace',
          meta: { title: '场景快照选择与启动' },
          component: () => import('@/views/CategoryWorkspaceView.vue')
        },
        {
          path: 'scenarios/:id',
          name: 'scenario-detail',
          meta: { title: '场景详情与启动控制' },
          component: () => import('@/views/ScenarioDetailView.vue')
        },
        {
          path: 'running',
          name: 'running',
          meta: { title: '运行中靶机与远程连接' },
          component: () => import('@/views/RunningView.vue')
        },
        {
          path: 'waf',
          name: 'waf',
          meta: { title: '内置 WAF 安全防护设备' },
          component: () => import('@/views/WafView.vue')
        },
        {
          path: 'infrastructure',
          name: 'infrastructure',
          meta: { title: 'PVE 靶机与五网口底座' },
          component: () => import('@/views/InfrastructureView.vue')
        }
      ]
    }
  ]
})

router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('drill_token')
  if (to.path !== '/login' && !token) {
    next('/login')
  } else {
    next()
  }
})

export default router
