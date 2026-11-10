<template>
  <div class="page-container workbench-page">
    <!-- 顶部：SRM 环境切换 -->
    <div class="env-switcher">
      <div
        v-for="env in environments"
        :key="env.key"
        class="env-card"
        :class="{ active: activeEnv === env.key, disabled: env.disabled }"
        @click="!env.disabled && switchEnv(env.key)"
      >
        <div class="env-card-icon" :style="{ background: env.color }">
          <el-icon :size="20" color="#fff"><component :is="env.icon" /></el-icon>
        </div>
        <div class="env-card-info">
          <div class="env-card-name">{{ env.name }}</div>
          <div class="env-card-site">
            <el-icon size="11"><LocationInformation /></el-icon>
            {{ env.site }}
          </div>
        </div>
        <el-icon v-if="activeEnv === env.key" class="env-card-check" size="16" color="#fff"><Select /></el-icon>
      </div>
    </div>

    <!-- 当前工作台信息栏 -->
    <div class="wb-toolbar">
      <div class="wb-toolbar-left">
        <h2 class="wb-title">{{ currentEnv.name }} 工作台</h2>
        <el-tag size="small" :type="currentEnv.fa ? 'primary' : 'success'" effect="light">
          {{ currentEnv.fa ? 'FA 供应' : '型材供应' }}
        </el-tag>
      </div>
      <div class="wb-toolbar-right">
        <el-tooltip content="环境连接状态" placement="bottom">
          <span class="conn-status">
            <i class="conn-dot"></i> {{ envStore.envType }} 测试环境
          </span>
        </el-tooltip>
        <el-button :icon="Refresh" size="small" plain @click="handleRefresh">刷新</el-button>
      </div>
    </div>

    <div class="wb-body">
      <!-- 顶部：单据查询 + 四组功能操作（同行等高，中间竖向分隔线） -->
      <div class="wb-top">
        <el-card class="wb-card query-card" shadow="never">
          <template #header>
            <div class="card-header">
              <el-icon size="15" color="#409eff"><Search /></el-icon>
              <span>单据查询</span>
            </div>
          </template>
          <el-input
            v-model="queryForm.keyword"
            placeholder="采购订单号 / 申请单号 / 送货单号 / 对账单号"
            clearable
            :prefix-icon="Search"
            @keyup.enter="handleQuery"
          />
          <el-input
            v-model="queryForm.supplierCode"
            placeholder="供应商编码（供应商相关功能使用）"
            clearable
            style="margin-top: 10px;"
          />
          <el-button type="primary" style="width: 100%; margin-top: 12px;" :icon="Search" @click="handleQuery">查 询</el-button>

          <div class="query-result" v-loading="queryLoading">
            <el-empty v-if="queryResults.length === 0" description="暂无查询结果" :image-size="64" />
            <div v-else class="result-list">
              <div v-for="r in queryResults" :key="r.id" class="result-item">
                <el-tag size="small" :type="r.tag">{{ r.status }}</el-tag>
                <span class="result-no">{{ r.no }}</span>
                <span class="result-type">{{ r.type }}</span>
              </div>
            </div>
          </div>
        </el-card>

        <div class="wb-main">
          <el-card v-for="group in currentGroups" :key="group.title" class="wb-card group-card" shadow="never">
            <template #header>
              <div class="card-header">
                <span class="group-bar" :style="{ background: group.color }"></span>
                <el-icon :size="15" :color="group.color"><component :is="group.icon" /></el-icon>
                <span>{{ group.title }}</span>
                <el-tag size="small" round effect="plain" class="group-count">{{ group.actions.length }}</el-tag>
              </div>
            </template>
            <div class="action-grid">
              <el-button
                v-for="action in group.actions"
                :key="action.name"
                :type="action.type || 'default'"
                :plain="action.plain !== false"
                class="action-btn"
                @click="handleAction(action)"
              >
                {{ action.name }}
              </el-button>
            </div>
          </el-card>
        </div>
      </div>

      <!-- 底部：操作日志（通栏，与上方横向分隔线） -->
      <div class="wb-log-wrap">
        <el-card class="wb-card log-card" shadow="never">
          <template #header>
            <div class="card-header">
              <el-icon size="15" color="#e6a23c"><Tickets /></el-icon>
              <span>操作日志</span>
              <span class="header-tip">（最多保留 200 条）</span>
              <el-button class="header-action" link size="small" :icon="Delete" @click="clearLogs">清空</el-button>
            </div>
          </template>
          <div class="log-list" ref="logListRef">
            <el-empty v-if="logs.length === 0" description="暂无操作日志" :image-size="56" />
            <div v-for="(log, idx) in logs" :key="idx" class="log-line" :class="log.level">
              <span class="log-time">[{{ log.time }}]</span>
              <span v-if="log.task" class="log-task">[{{ log.task }}]</span>
              {{ log.message }}
            </div>
          </div>
        </el-card>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  LocationInformation, Select, Search, Refresh, Delete, Tickets,
  ShoppingCart, OfficeBuilding, Money,
} from '@element-plus/icons-vue'
import { envConfigApi } from '../../api/envConfig'
import { useEnvStore } from '../../stores/env'

const envStore = useEnvStore()

// 视觉配置映射（按 site + system_type）
const visualConfig = {
  '东莞-FA':   { icon: ShoppingCart,    color: 'linear-gradient(135deg, #13c2c2, #0e9a9a)', fa: true },
  '东莞-型材': { icon: OfficeBuilding,  color: 'linear-gradient(135deg, #67c23a, #4a9e26)', fa: false },
  '苏州-FA':   { icon: ShoppingCart,    color: 'linear-gradient(135deg, #2f7fd6, #1f5fa8)', fa: true },
  '苏州-型材': { icon: OfficeBuilding,  color: 'linear-gradient(135deg, #e6a23c, #cf8a24)', fa: false },
}

const envKeyMap = { '东莞-FA': 'dg-fa', '东莞-型材': 'dg-xc', '苏州-FA': 'sz-fa', '苏州-型材': 'sz-xc' }

// ===== 环境配置（从 API 获取） =====
const environments = ref([])
const activeEnv = ref('')
const currentEnv = computed(() => environments.value.find(e => e.key === activeEnv.value) || { name: '', fa: false })

const loadEnvironments = async () => {
  try {
    const res = await envConfigApi.list({ category: 'SRM', env_type: envStore.envType, status: '启用' })
    const items = res.data?.items || []
    environments.value = items.map(item => {
      const vk = `${item.site}-${item.system_type}`
      const visual = visualConfig[vk] || visualConfig['东莞-FA']
      return {
        key: envKeyMap[vk] || vk,
        name: item.name,
        site: item.site,
        fa: visual.fa,
        icon: visual.icon,
        color: visual.color,
        dbInfo: `${item.db_user}@${item.db_host}:${item.db_port}/${item.db_name}`,
        configId: item.id,
      }
    })
    if (environments.value.length > 0 && !environments.value.find(e => e.key === activeEnv.value)) {
      activeEnv.value = environments.value[0].key
    }
    if (environments.value.length === 0) {
      activeEnv.value = ''
    }
  } catch (e) {
    // 错误已由拦截器处理
  }
}

// 全局环境类型变化时自动重新加载
watch(() => envStore.envType, (val) => {
  activeEnv.value = ''
  loadEnvironments().then(() => {
    addLog(`已切换至 ${val} 环境`, 'success')
  })
})

// ===== 各环境操作分组（后续对接实际接口） =====
const faGroups = [
  { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
    { name: '获取token', type: 'primary' }, { name: '供应商查询' }, { name: '物料查询' },
    { name: '导入采购单' }, { name: '执行采购SQL', type: 'warning' },
  ]},
  { title: '供应商管理', icon: OfficeBuilding, color: '#7c6ef0', actions: [
    { name: '供应商注册' }, { name: '注册审核', type: 'warning' }, { name: '信息变更' },
    { name: '供应商考核' }, { name: '黑名单管理', type: 'danger', plain: true },
  ]},
  { title: '采购管理', icon: ShoppingCart, color: '#13c2c2', actions: [
    { name: '采购申请' }, { name: '创建采购订单', type: 'primary' }, { name: '订单查询' },
    { name: '订单变更' }, { name: '订单关闭' }, { name: '送货预约' },
    { name: '发货通知', type: 'success' }, { name: '取消订单', type: 'danger', plain: true },
  ]},
  { title: '收货对账', icon: Money, color: '#67c23a', actions: [
    { name: '到货登记' }, { name: '收货确认', type: 'success' }, { name: '退货单' },
    { name: '对账单查询' }, { name: '结算单' }, { name: '发票登记' },
  ]},
]

const xcGroups = [
  { title: '通用', icon: Tickets, color: '#e6a23c', actions: [
    { name: '获取token', type: 'primary' }, { name: '供应商查询' }, { name: '物料查询' },
    { name: '执行采购SQL', type: 'warning' },
  ]},
  { title: '供应商管理', icon: OfficeBuilding, color: '#7c6ef0', actions: [
    { name: '供应商注册' }, { name: '注册审核', type: 'warning' }, { name: '供应商考核' },
    { name: '黑名单管理', type: 'danger', plain: true },
  ]},
  { title: '型材采购', icon: ShoppingCart, color: '#13c2c2', actions: [
    { name: '型材采购申请' }, { name: '创建型材订单', type: 'primary' }, { name: '订单查询' },
    { name: '订单变更' }, { name: '发货通知', type: 'success' }, { name: '取消订单', type: 'danger', plain: true },
  ]},
  { title: '收货结算', icon: Money, color: '#67c23a', actions: [
    { name: '型材到货登记' }, { name: '收货确认', type: 'success' }, { name: '型材退货' },
    { name: '对账单查询' }, { name: '发票登记' },
  ]},
]

const groupConfig = {
  'dg-fa': faGroups,
  'sz-fa': faGroups,
  'dg-xc': xcGroups,
  'sz-xc': xcGroups,
}
const currentGroups = computed(() => groupConfig[activeEnv.value] || [])

// ===== 查询 =====
const queryForm = reactive({ keyword: '', supplierCode: '' })
const queryLoading = ref(false)
const queryResults = ref([])

const handleQuery = () => {
  if (!queryForm.keyword) {
    ElMessage.warning('请输入采购订单号、申请单号、送货单号或对账单号')
    return
  }
  queryLoading.value = true
  queryResults.value = []
  addLog(`查询：${queryForm.keyword}`, 'info')
  // 后续对接真实接口，当前仅模拟加载
  setTimeout(() => {
    queryLoading.value = false
    addLog(`查询完成：${queryForm.keyword}（接口待接入）`, 'muted')
  }, 500)
}

// ===== 操作日志 =====
const logs = ref([])
const logListRef = ref(null)

const nowTime = () => {
  const d = new Date()
  const pad = n => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

const addLog = (message, level = 'info', task = '') => {
  logs.value.unshift({ time: nowTime(), message, level, task })
  if (logs.value.length > 200) logs.value = logs.value.slice(0, 200)
}

const clearLogs = () => {
  logs.value = []
  ElMessage.success('日志已清空')
}

// ===== 环境切换 / 操作 =====
const switchEnv = (key) => {
  if (activeEnv.value === key) return
  activeEnv.value = key
  const env = environments.value.find(e => e.key === key)
  queryResults.value = []
  if (env) addLog(`已切换至 ${env.name}（${envStore.envType}）`, 'success')
}

const handleRefresh = () => {
  addLog(`刷新 ${currentEnv.value.name} 工作台数据（接口待接入）`, 'muted')
  ElMessage.info('数据刷新接口待接入')
}

const handleAction = (action) => {
  if (action.disabled) return
  // 后续在此分发具体业务逻辑
  ElMessage.info(`「${action.name}」功能开发中，敬请期待`)
  addLog(`${action.name} 执行中…（功能待接入）`, 'info', `TASK-${Date.now().toString().slice(-4)}`)
}

onMounted(() => {
  loadEnvironments()
})
</script>

<style scoped>
/* ===== 环境切换卡片 ===== */
.env-switcher {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
  align-items: stretch;
}

.env-switcher:has(.env-card:empty) {
  display: none;
}

.env-switcher:not(:has(.env-card)) {
  margin-bottom: 0;
}

.env-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 18px;
  background: var(--bg-card);
  border: 1.5px solid var(--border-color);
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.25s ease;
  overflow: hidden;
}

.env-card:hover {
  border-color: #87e8de;
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}

.env-card.active {
  border-color: #13c2c2;
  box-shadow: 0 4px 16px rgba(19, 194, 194, 0.25);
}

.env-card.active::after {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  width: 100%;
  height: 3px;
  background: #13c2c2;
}

.env-card.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.env-card.disabled:hover {
  border-color: var(--border-color);
  box-shadow: none;
  transform: none;
}

.env-card-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.env-card-info {
  flex: 1;
  min-width: 0;
}

.env-card-name {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  white-space: nowrap;
}

.env-card-site {
  display: flex;
  align-items: center;
  gap: 3px;
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 3px;
}

.env-card-check {
  position: absolute;
  top: 0;
  right: 0;
  background: #13c2c2;
  border-bottom-left-radius: 10px;
  padding: 2px 2px 4px 4px;
}

/* ===== 工具栏 ===== */
.wb-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.wb-toolbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.wb-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-primary);
  position: relative;
  padding-left: 12px;
}

.wb-title::before {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 4px;
  height: 16px;
  background: #13c2c2;
  border-radius: 2px;
}

.wb-toolbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.conn-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-regular);
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 14px;
  padding: 4px 12px;
}

.conn-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--success-color);
  box-shadow: 0 0 0 3px rgba(103, 194, 58, 0.15);
}

/* ===== 主体布局：上方查询+操作同行，下方日志通栏 ===== */
.wb-body {
  display: flex;
  flex-direction: column;
}

.wb-top {
  display: grid;
  grid-template-columns: 360px 1fr;
  align-items: stretch;
}

.wb-card {
  border-radius: var(--radius-base);
}

.wb-card :deep(.el-card__header) {
  padding: 12px 16px;
}

.wb-card :deep(.el-card__body) {
  padding: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.header-tip {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-secondary);
}

.header-action {
  margin-left: auto;
}

/* ===== 单据查询卡片：与右侧分组等高，结果区自动填满 ===== */
.query-card {
  display: flex;
  flex-direction: column;
  margin-right: 20px;
}

.query-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* ===== 查询结果 ===== */
.query-result {
  flex: 1;
  margin-top: 14px;
  min-height: 140px;
  overflow-y: auto;
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-small);
  padding: 8px;
  background: #fafbfc;
}

.result-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 8px;
  border-radius: 4px;
  font-size: 13px;
}

.result-item:hover {
  background: #e6fffb;
}

.result-no {
  color: var(--text-primary);
  font-weight: 500;
}

.result-type {
  margin-left: auto;
  color: var(--text-secondary);
  font-size: 12px;
}

/* ===== 底部日志区：与上方卡片横向分隔线 ===== */
.wb-log-wrap {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--border-color);
}

.log-list {
  height: 200px;
  overflow-y: auto;
  background: #fafbfc;
  border-radius: var(--radius-small);
  padding: 10px 12px;
}

.log-line {
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--text-regular);
  word-break: break-all;
}

.log-line.success { color: var(--success-color); }
.log-line.danger { color: var(--danger-color); }
.log-line.muted { color: var(--text-secondary); }

.log-time {
  color: var(--text-secondary);
  margin-right: 4px;
}

.log-task {
  color: #13c2c2;
  margin-right: 4px;
}

/* ===== 操作分组：4列并排，组内按钮竖向排列，左侧竖向分隔线 ===== */
.wb-main {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  align-items: stretch;
  padding-left: 20px;
  border-left: 1px solid var(--border-color);
}

.group-card {
  display: flex;
  flex-direction: column;
}

.group-card :deep(.el-card__body) {
  flex: 1;
  padding: 12px;
}

.group-card :deep(.el-card__header) {
  padding: 10px 12px;
}

.group-bar {
  width: 3px;
  height: 14px;
  border-radius: 2px;
}

.group-count {
  margin-left: auto;
  color: var(--text-secondary);
}

.action-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

.action-btn {
  margin: 0 !important;
  width: 100%;
  height: 36px;
  border-radius: 6px;
  font-size: 13px;
  padding: 0 10px;
  transition: all 0.2s ease;
}

.action-btn:not(:disabled):hover {
  transform: translateX(2px);
  box-shadow: 0 2px 8px rgba(19, 194, 194, 0.2);
}

/* ===== 响应式 ===== */
@media (max-width: 1500px) {
  .wb-top {
    grid-template-columns: 320px 1fr;
  }
}

/* 1100px 以上稳定保持 4 列竖排 */
@media (max-width: 1100px) {
  .wb-main {
    grid-template-columns: repeat(2, 1fr);
  }
}

/* 窄屏：查询区与操作区上下堆叠，竖向分隔线转为横向 */
@media (max-width: 1000px) {
  .env-switcher {
    grid-template-columns: repeat(2, 1fr);
  }
  .wb-top {
    grid-template-columns: 1fr;
  }
  .query-card {
    margin-right: 0;
    margin-bottom: 20px;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--border-color);
  }
  .wb-main {
    padding-left: 0;
    border-left: none;
  }
}

@media (max-width: 768px) {
  .wb-main {
    grid-template-columns: 1fr;
  }
  .env-switcher {
    grid-template-columns: 1fr;
  }
}
</style>
