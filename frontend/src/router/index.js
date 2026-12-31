import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import MainLayout from '../views/layout/MainLayout.vue'
import { canVisit } from '../security/access'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../views/auth/LoginView.vue'), meta: { title: '登录', public: true } },
  { path: '/register', redirect: '/login' },
  {
    path: '/',
    component: MainLayout,
    redirect: '/access',
    children: [
      { path: 'access', name: 'Access', component: () => import('../views/auth/AccessView.vue'), meta: { title: '我的访问权限' } },
      { path: 'settings/env-metadata', name: 'EnvMetadata', component: () => import('../views/settings/EnvMetadataView.vue'), meta: { title: '环境信息' } },
      { path: 'settings/audit', name: 'Audit', component: () => import('../views/settings/AuditView.vue'), meta: { title: '安全审计' } },
      { path: 'dashboard', name: 'Dashboard', component: () => import('../views/dashboard/DashboardView.vue'), meta: { title: '数据看板', icon: 'Odometer' } },
      { path: 'workbench', name: 'Workbench', component: () => import('../views/workbench/WorkbenchView.vue'), meta: { title: 'WMS工作台', icon: 'Monitor' } },
      { path: 'srm-workbench', name: 'SrmWorkbench', component: () => import('../views/srm/SrmWorkbenchView.vue'), meta: { title: 'SRM工作台', icon: 'Connection' } },
      { path: 'oms-workbench', name: 'OmsWorkbench', component: () => import('../views/workbench/WorkbenchView.vue'), props: { category: 'OMS' }, meta: { title: 'OMS工作台', icon: 'ShoppingCart' } },
      { path: 'cases', name: 'CaseList', component: () => import('../views/cases/CaseListView.vue'), meta: { title: '用例管理', icon: 'Document' } },
      { path: 'cases/new', name: 'CaseCreate', component: () => import('../views/cases/CaseFormView.vue'), meta: { title: '新建用例', hidden: true } },
      { path: 'cases/:id/edit', name: 'CaseEdit', component: () => import('../views/cases/CaseFormView.vue'), meta: { title: '编辑用例', hidden: true } },
      { path: 'scenarios', name: 'ScenarioList', component: () => import('../views/scenarios/ScenarioListView.vue'), meta: { title: '业务场景库', icon: 'Files' } },
      { path: 'scenarios/new', name: 'ScenarioCreate', component: () => import('../views/scenarios/ScenarioFormView.vue'), meta: { title: '新建场景', hidden: true } },
      { path: 'scenarios/:id/edit', name: 'ScenarioEdit', component: () => import('../views/scenarios/ScenarioFormView.vue'), meta: { title: '编辑场景', hidden: true } },
      { path: 'plans', name: 'PlanList', component: () => import('../views/plans/PlanListView.vue'), meta: { title: '测试计划', icon: 'Calendar' } },
      { path: 'plans/:id', name: 'PlanDetail', component: () => import('../views/plans/PlanDetailView.vue'), meta: { title: '计划详情', hidden: true } },
      { path: 'executions/:planId', name: 'Execution', component: () => import('../views/executions/ExecutionView.vue'), meta: { title: '测试执行', hidden: true } },
      { path: 'reports/:planId', name: 'Report', component: () => import('../views/reports/ReportView.vue'), meta: { title: '测试报告', hidden: true } },
      { path: 'automation/debug', name: 'ApiDebug', component: () => import('../views/automation/ApiDebugView.vue'), meta: { title: '接口调试', icon: 'Aim' } },
      { path: 'automation/cases', name: 'ApiCaseList', component: () => import('../views/automation/ApiCaseListView.vue'), meta: { title: '接口用例', icon: 'Document' } },
      { path: 'automation/cases/new', name: 'ApiCaseCreate', component: () => import('../views/automation/ApiCaseFormView.vue'), meta: { title: '新建接口用例', hidden: true } },
      { path: 'automation/cases/:id/edit', name: 'ApiCaseEdit', component: () => import('../views/automation/ApiCaseFormView.vue'), meta: { title: '编辑接口用例', hidden: true } },
      { path: 'automation/flows', name: 'ApiFlowList', component: () => import('../views/automation/ApiFlowListView.vue'), meta: { title: '场景编排', icon: 'Share' } },
      { path: 'automation/flows/new', name: 'ApiFlowCreate', component: () => import('../views/automation/ApiFlowFormView.vue'), meta: { title: '新建接口场景', hidden: true } },
      { path: 'automation/flows/:id/edit', name: 'ApiFlowEdit', component: () => import('../views/automation/ApiFlowFormView.vue'), meta: { title: '编辑接口场景', hidden: true } },
      { path: 'automation/runs', name: 'ApiRunList', component: () => import('../views/automation/ApiRunListView.vue'), meta: { title: '执行报告', icon: 'DataAnalysis' } },
      { path: 'automation/runs/:id', name: 'ApiRunDetail', component: () => import('../views/automation/ApiRunDetailView.vue'), meta: { title: '执行详情', hidden: true } },
      { path: 'automation/tasks', name: 'ApiTaskList', component: () => import('../views/automation/ApiTaskListView.vue'), meta: { title: '任务中心', icon: 'Timer' } },
      { path: 'load-test', name: 'LoadTest', component: () => import('../views/loadtest/LoadTestView.vue'), meta: { title: '接口压测', icon: 'Cpu' } },
      { path: 'tools/json', name: 'JsonTool', component: () => import('../views/tools/JsonToolView.vue'), meta: { title: 'JSON工具', icon: 'Files' } },
      { path: 'tools/word-count', name: 'WordCount', component: () => import('../views/tools/WordCountView.vue'), meta: { title: '字数统计', icon: 'EditPen' } },
      { path: 'tools/qrcode', name: 'QrCode', component: () => import('../views/tools/QrCodeView.vue'), meta: { title: '二维码生成', icon: 'Grid' } },
      { path: 'settings/env-config', name: 'EnvConfig', component: () => import('../views/settings/EnvConfigView.vue'), meta: { title: '环境配置', icon: 'SetUp' } },
      { path: 'stock-insight', name: 'StockInsight', component: () => import('../views/stock/StockInsightView.vue'), meta: { title: '资讯及政策' } },
      { path: 'stock-strategy', name: 'StockStrategy', component: () => import('../views/stock/StockStrategyView.vue'), meta: { title: '投资策略' } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由守卫：未登录跳登录页，超时自动退出
router.beforeEach(async (to, from, next) => {
  const auth = useAuthStore()
  // 公开页面（登录/注册）直接放行
  if (to.meta.public) {
    // 已登录时访问登录页，直接跳首页
    if (auth.isLoggedIn && !auth.checkTimeout() && to.path === '/login') {
      return next('/access')
    }
    return next()
  }
  // 受保护页面：检查登录状态 + 超时
  if (!auth.isLoggedIn) {
    return next('/login')
  }
  if (auth.checkTimeout()) {
    return next('/login')
  }
  auth.updateActive()
  try {
    await auth.refreshUser()
  } catch {
    auth.logout()
    return next('/login')
  }
  if (!canVisit(auth.user, to.path)) return next('/access')
  next()
})

export default router
