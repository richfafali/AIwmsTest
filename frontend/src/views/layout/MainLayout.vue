<template>
  <el-container class="app-root" :style="{ '--content-left': collapsed ? '64px' : '220px' }">
    <el-aside :width="collapsed ? '64px' : '220px'" class="sidebar">
      <div class="sidebar-logo" @click="collapsed = !collapsed">
        <el-icon size="24" color="#409eff"><Box /></el-icon>
        <span v-show="!collapsed" class="logo-text">WMS 智测平台</span>
        <el-icon v-show="collapsed" size="14" color="#909399" class="collapse-icon"><Fold /></el-icon>
      </div>
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        background-color="transparent"
        text-color="#bfcbd9"
        active-text-color="#fff"
        :unique-opened="true"
        router
        class="sidebar-menu"
      >
        <template v-for="item in menuItems" :key="item.path">
          <!-- 二级菜单 -->
          <el-sub-menu v-if="item.children" :index="item.path">
            <template #title>
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.title }}</span>
            </template>
            <el-menu-item
              v-for="child in item.children"
              :key="child.path"
              :index="child.path"
            >
              <el-icon><component :is="child.icon" /></el-icon>
              <template #title>{{ child.title }}</template>
            </el-menu-item>
          </el-sub-menu>
          <!-- 一级菜单 -->
          <el-menu-item v-else :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <template #title>{{ item.title }}</template>
          </el-menu-item>
        </template>
      </el-menu>
      <!-- 隐藏入口：常驻侧边栏最底部，低调样式 -->
      <div
        v-if="canVisit(authStore.user, '/stock-insight')"
        class="stealth-entry"
        :class="{ active: route.path === '/stock-insight' }"
        :title="collapsed ? '资讯及政策' : ''"
        @click="router.push('/stock-insight')"
      >
        <el-icon :size="14"><Reading /></el-icon>
        <span v-show="!collapsed" class="stealth-text">资讯及政策</span>
      </div>
      <div
        v-if="canVisit(authStore.user, '/stock-strategy')"
        class="stealth-entry"
        :class="{ active: route.path === '/stock-strategy' }"
        :title="collapsed ? '投资策略' : ''"
        @click="router.push('/stock-strategy')"
      >
        <el-icon :size="14"><TrendCharts /></el-icon>
        <span v-show="!collapsed" class="stealth-text">投资策略</span>
      </div>
    </el-aside>

    <el-container>
      <el-header class="app-header">
        <div class="header-left">
          <el-icon size="18" color="#909399" style="cursor:pointer" @click="collapsed = !collapsed">
            <Fold v-if="!collapsed" /><Expand v-else />
          </el-icon>
          <el-breadcrumb separator="/" class="header-breadcrumb">
            <el-breadcrumb-item :to="{ path: '/dashboard' }">首页</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>
        <div class="header-right">
          <el-select v-if="authStore.user?.scopes?.length" :model-value="authStore.scopeId" aria-label="资源范围" style="width: 150px" @change="changeScope">
            <el-option v-for="scope in authStore.user.scopes" :key="scope.id" :label="scope.name" :value="String(scope.id)" />
          </el-select>
          <div class="env-type-toggle">
            <div
              v-for="t in envTypeOptions"
              :key="t"
              class="env-type-pill"
              :class="{ active: envStore.envType === t }"
              @click="envStore.setEnvType(t)"
            >{{ t }}</div>
          </div>
          <el-divider direction="vertical" />
          <el-tooltip content="刷新数据" placement="bottom">
            <el-icon size="18" color="#909399" style="cursor:pointer" @click="refreshPage"><Refresh /></el-icon>
          </el-tooltip>
          <el-divider direction="vertical" />
          <el-dropdown trigger="click" @command="handleCommand">
            <div class="user-dropdown-trigger">
              <el-avatar :size="32" style="background:#409eff">{{ userInitial }}</el-avatar>
              <span class="user-name">{{ displayName }}</span>
              <el-icon size="12" color="#909399"><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>
                  <el-icon><User /></el-icon>
                  {{ authStore.user?.username || '未知' }}
                </el-dropdown-item>
                <el-dropdown-item divided>
                  <el-icon><UserFilled /></el-icon>
                  角色: {{ roleText }}
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <el-main class="app-main">
        <router-view v-slot="{ Component }">
          <component :is="Component" :key="`${authStore.scopeId}:${$route.fullPath}`" />
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Reading, TrendCharts } from '@element-plus/icons-vue'
import { useAuthStore } from '../../stores/auth'
import { canVisit } from '../../security/access'
import { useEnvStore } from '../../stores/env'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const envStore = useEnvStore()
const collapsed = ref(false)
const envTypeOptions = ['STG', 'UAT']
const changeScope = (id) => {
  authStore.selectScope(id)
  envStore.setTestEnv(null)
  router.replace('/access')
}

const activeMenu = computed(() => {
  const path = route.path
  if (path.startsWith('/cases')) return '/cases'
  if (path.startsWith('/scenarios')) return '/scenarios'
  if (path.startsWith('/plans') || path.startsWith('/executions') || path.startsWith('/reports')) return '/plans'
  if (path.startsWith('/automation/cases')) return '/automation/cases'
  if (path.startsWith('/automation/flows')) return '/automation/flows'
  if (path.startsWith('/automation/runs')) return '/automation/runs'
  if (path.startsWith('/automation')) return path
  if (path.startsWith('/settings')) return path
  return path
})
const currentTitle = computed(() => route.meta.title || '')

const allMenuItems = [
  { path: '/access', title: '我的访问权限', icon: 'User' },
  { path: '/dashboard', title: '数据看板', icon: 'Odometer' },
  { path: '/workbench', title: 'WMS工作台', icon: 'Monitor' },
  { path: '/srm-workbench', title: 'SRM工作台', icon: 'Connection' },
  { path: '/oms-workbench', title: 'OMS工作台', icon: 'ShoppingCart' },
  { path: '/testing', title: '测试管理', icon: 'Notebook', children: [
    { path: '/cases', title: '用例管理', icon: 'Document' },
    { path: '/scenarios', title: '业务场景库', icon: 'Files' },
    { path: '/plans', title: '测试计划', icon: 'Calendar' },
  ]},
  { path: '/automation', title: '接口自动化', icon: 'Link', children: [
    { path: '/automation/debug', title: '接口调试', icon: 'Aim' },
    { path: '/automation/cases', title: '接口用例', icon: 'Document' },
    { path: '/automation/flows', title: '场景编排', icon: 'Share' },
    { path: '/automation/runs', title: '执行报告', icon: 'DataAnalysis' },
    { path: '/automation/tasks', title: '任务中心', icon: 'Timer' },
  ]},
  { path: '/load-test', title: '接口压测', icon: 'Cpu' },
  { path: '/tools', title: '在线工具', icon: 'Tools', children: [
    { path: '/tools/json', title: 'JSON工具', icon: 'Files' },
    { path: '/tools/word-count', title: '字数统计', icon: 'EditPen' },
    { path: '/tools/qrcode', title: '二维码生成', icon: 'Grid' },
  ]},
  { path: '/settings', title: '系统设置', icon: 'Setting', children: [
    { path: '/settings/env-config', title: '环境配置', icon: 'SetUp' },
    { path: '/settings/env-metadata', title: '环境信息', icon: 'SetUp' },
    { path: '/settings/audit', title: '安全审计', icon: 'Document' },
  ]},
]

const menuItems = computed(() => allMenuItems.map(item => item.children
  ? { ...item, children: item.children.filter(child => canVisit(authStore.user, child.path)) }
  : item).filter(item => item.children ? item.children.length : canVisit(authStore.user, item.path)))

const displayName = computed(() => authStore.user?.display_name || authStore.user?.username || '用户')
const userInitial = computed(() => (displayName.value || 'U').charAt(0).toUpperCase())
const roleText = computed(() => {
  const role = authStore.user?.role
  if (role === 'admin') return '管理员'
  if (role === 'test_lead') return '测试负责人'
  if (role === 'tester') return '测试工程师'
  if (role === 'viewer') return '报告只读人员'
  return role || '未知'
})

const refreshPage = () => {
  window.location.reload()
}

const handleCommand = async (cmd) => {
  if (cmd === 'logout') {
    try {
      await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
        confirmButtonText: '退出',
        cancelButtonText: '取消',
        type: 'warning',
      })
      authStore.logout()
      ElMessage.success('已退出登录')
      router.push('/login')
    } catch (e) {
      // 用户取消
    }
  }
}

// ===== 超时自动退出检测 =====
let timeoutTimer = null
// mousemove 被移除以避免高频同步写 localStorage 造成的卡顿
const ACTIVITY_EVENTS = ['mousedown', 'keydown', 'click', 'scroll', 'touchstart']
let lastActiveAt = 0

// 节流：最多每 2 秒记录一次活跃时间
const onActivity = () => {
  const now = Date.now()
  if (now - lastActiveAt < 2000) return
  lastActiveAt = now
  authStore.updateActive()
}

const checkTimeout = () => {
  if (authStore.checkTimeout()) {
    ElMessage.warning('长时间未操作，已自动退出登录')
    router.push('/login')
  }
}

onMounted(() => {
  // 监听用户活动，更新最后操作时间
  ACTIVITY_EVENTS.forEach(evt => {
    document.addEventListener(evt, onActivity, { passive: true })
  })
  // 每 30 秒检查一次是否超时
  timeoutTimer = setInterval(checkTimeout, 30 * 1000)
})

onBeforeUnmount(() => {
  ACTIVITY_EVENTS.forEach(evt => {
    document.removeEventListener(evt, onActivity)
  })
  if (timeoutTimer) clearInterval(timeoutTimer)
})
</script>

<style scoped>
.sidebar {
  background: var(--sidebar-bg);
  transition: width 0.3s ease;
  overflow-x: hidden;
  display: flex;
  flex-direction: column;
}

.sidebar-logo {
  height: var(--header-height);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  cursor: pointer;
  border-bottom: 1px solid rgba(255,255,255,0.08);
  white-space: nowrap;
}

.logo-text {
  color: #fff;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: 1px;
}

.collapse-icon {
  margin-left: 4px;
}

.sidebar-menu {
  border-right: none;
  padding-top: 8px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
}

/* ===== 侧边栏底部隐藏入口 ===== */
.stealth-entry {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 34px;
  margin: 6px 10px 10px;
  border-radius: 8px;
  color: rgba(191, 203, 217, 0.28);
  font-size: 12px;
  letter-spacing: 1px;
  cursor: pointer;
  user-select: none;
  transition: all 0.25s ease;
}

.stealth-entry:hover {
  color: rgba(255, 255, 255, 0.82);
  background: rgba(255, 255, 255, 0.06);
}

.stealth-entry.active {
  color: #fff;
  background: linear-gradient(90deg, rgba(64, 158, 255, 0.28), rgba(64, 158, 255, 0.08));
}

.stealth-text {
  opacity: 0.8;
}

.sidebar-menu :deep(.el-menu-item) {
  border-radius: 8px;
  margin: 4px 10px;
  height: 46px;
  line-height: 46px;
  transition: all 0.25s ease;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background: rgba(255,255,255,0.08) !important;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(64,158,255,0.3), rgba(64,158,255,0.1)) !important;
  box-shadow: inset 3px 0 0 var(--primary-color);
}

.sidebar-menu :deep(.el-sub-menu__title) {
  border-radius: 8px;
  margin: 4px 10px;
  height: 46px;
  line-height: 46px;
  transition: all 0.25s ease;
}

.sidebar-menu :deep(.el-sub-menu__title:hover) {
  background: rgba(255,255,255,0.08) !important;
}

.sidebar-menu :deep(.el-sub-menu .el-menu-item) {
  padding-left: 52px !important;
  min-width: auto;
}

.app-header {
  height: var(--header-height) !important;
  background: #fff;
  border-bottom: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.04);
  z-index: 10;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-breadcrumb {
  font-size: 14px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.env-type-toggle {
  display: flex;
  align-items: center;
  background: #f0f2f5;
  border-radius: 20px;
  padding: 2px;
}

.env-type-pill {
  padding: 4px 14px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  border-radius: 18px;
  cursor: pointer;
  transition: all 0.25s ease;
  user-select: none;
}

.env-type-pill:hover {
  color: var(--primary-color);
}

.env-type-pill.active {
  background: linear-gradient(135deg, #409eff, #2f78d1);
  color: #fff;
  box-shadow: 0 2px 6px rgba(64, 158, 255, 0.35);
}

.user-dropdown-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 8px;
  transition: background 0.2s ease;
}

.user-dropdown-trigger:hover {
  background: rgba(0, 0, 0, 0.04);
}

.user-name {
  font-size: 13px;
  color: var(--text-regular);
}

.app-main {
  background: var(--bg-page);
  overflow-y: auto;
  padding: 0 0 56px 0;
}

.app-root {
  height: 100vh;
}
</style>
