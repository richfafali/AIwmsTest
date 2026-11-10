<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <div class="header-main">
        <el-button :icon="Back" @click="$router.push('/automation/runs')">返回</el-button>
        <h2>{{ run.run_no || '执行详情' }}</h2>
        <span class="run-name">{{ run.name }}</span>
        <el-tag v-if="run.status" :type="statusTag(run.status)" size="small">{{ run.status }}</el-tag>
      </div>
      <div>
        <el-button :icon="Download" @click="handleExport('html')">导出 HTML</el-button>
        <el-button :icon="Download" @click="handleExport('csv')">导出 CSV</el-button>
      </div>
    </div>

    <div class="kpi-grid" style="grid-template-columns: repeat(6, 1fr);">
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #409eff, #66b1ff)">
          <el-icon size="22"><Document /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value">{{ run.total ?? 0 }}</div>
          <div class="kpi-label">总数</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #67c23a, #85ce61)">
          <el-icon size="22"><CircleCheck /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--success-color)">{{ run.passed ?? 0 }}</div>
          <div class="kpi-label">通过</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #f56c6c, #f78989)">
          <el-icon size="22"><CircleClose /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--danger-color)">{{ run.failed ?? 0 }}</div>
          <div class="kpi-label">失败</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #e6a23c, #ebb563)">
          <el-icon size="22"><Warning /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--warning-color)">{{ run.blocked ?? 0 }}</div>
          <div class="kpi-label">阻塞</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #909399, #a6a9ad)">
          <el-icon size="22"><Minus /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--info-color)">{{ run.skipped ?? 0 }}</div>
          <div class="kpi-label">跳过</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #409eff, #79bbff)">
          <el-icon size="22"><TrendCharts /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--primary-color)">{{ run.pass_rate ?? 0 }}%</div>
          <div class="kpi-label">通过率</div>
        </div>
      </div>
    </div>

    <el-card>
      <template #header><span style="font-weight: 600;">步骤明细 ({{ steps.length }})</span></template>
      <el-table :data="steps" border fit style="width: 100%">
        <el-table-column prop="step_no" label="步骤号" width="80" align="center" />
        <el-table-column prop="name" label="名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="stepStatusTag(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="请求" min-width="280" show-overflow-tooltip>
          <template #default="{ row }">
            <el-tag :type="methodTag(row.req_method)" size="small" style="margin-right: 6px;">{{ row.req_method }}</el-tag>
            <span class="req-url">{{ row.req_url }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="resp_status" label="响应状态" width="100" align="center">
          <template #default="{ row }">
            <span :style="{ color: respStatusColor(row.resp_status) }">{{ row.resp_status }}</span>
          </template>
        </el-table-column>
        <el-table-column label="耗时(ms)" width="100" align="center">
          <template #default="{ row }">{{ row.resp_time_ms ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="failure_reason" label="失败原因" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.failure_reason || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="170" align="center" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">详情</el-button>
            <el-button size="small" type="danger" @click="openDefect(row)">提缺陷</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="detailVisible" title="执行步骤详情" width="900px" top="6vh">
      <template v-if="currentStep">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="步骤号">{{ currentStep.step_no }}</el-descriptions-item>
          <el-descriptions-item label="名称">{{ currentStep.name }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="stepStatusTag(currentStep.status)" size="small">{{ currentStep.status }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="请求方法">{{ currentStep.req_method }}</el-descriptions-item>
          <el-descriptions-item label="响应状态">{{ currentStep.resp_status }}</el-descriptions-item>
          <el-descriptions-item label="耗时">{{ currentStep.resp_time_ms }} ms</el-descriptions-item>
          <el-descriptions-item label="请求地址" :span="3">{{ currentStep.req_url }}</el-descriptions-item>
          <el-descriptions-item v-if="currentStep.failure_reason" label="失败原因" :span="3">{{ currentStep.failure_reason }}</el-descriptions-item>
        </el-descriptions>

        <div class="detail-section">
          <div class="detail-title">请求头</div>
          <JsonViewer :value="currentStep.req_headers" />
        </div>
        <div class="detail-section">
          <div class="detail-title">请求体</div>
          <JsonViewer :value="currentStep.req_body" />
        </div>
        <div class="detail-section">
          <div class="detail-title">响应头</div>
          <JsonViewer :value="currentStep.resp_headers" />
        </div>
        <div class="detail-section">
          <div class="detail-title">响应体</div>
          <JsonViewer :value="currentStep.resp_body" />
        </div>

        <div class="detail-section" v-if="currentStep.assert_results && currentStep.assert_results.length">
          <div class="detail-title">断言结果</div>
          <el-table :data="currentStep.assert_results" border size="small">
            <el-table-column prop="type" label="类型" width="100" align="center" />
            <el-table-column prop="target" label="目标" min-width="140" show-overflow-tooltip />
            <el-table-column prop="operator" label="操作符" width="100" align="center" />
            <el-table-column prop="expected" label="期望值" min-width="140" show-overflow-tooltip />
            <el-table-column prop="actual" label="实际值" min-width="140" show-overflow-tooltip />
            <el-table-column label="结果" width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="row.pass ? 'success' : 'danger'" size="small">{{ row.pass ? '通过' : '失败' }}</el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <div class="detail-section" v-if="currentStep.extracted_vars && Object.keys(currentStep.extracted_vars).length">
          <div class="detail-title">提取变量</div>
          <JsonViewer :value="currentStep.extracted_vars" />
        </div>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="defectVisible" title="提交缺陷" width="520px">
      <el-form :model="defectForm" label-width="90px">
        <el-form-item label="关联步骤">
          <span>{{ defectStep ? `${defectStep.step_no} ${defectStep.name}` : '' }}</span>
        </el-form-item>
        <el-form-item label="标题" required>
          <el-input v-model="defectForm.title" placeholder="请输入缺陷标题" />
        </el-form-item>
        <el-form-item label="严重程度">
          <el-select v-model="defectForm.severity" style="width: 100%">
            <el-option v-for="s in severities" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="指派给">
          <el-input v-model="defectForm.assignee" placeholder="指派人（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="defectVisible = false">取消</el-button>
        <el-button type="primary" @click="submitDefect">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Back, Download, Document, CircleCheck, CircleClose, Warning, Minus, TrendCharts } from '@element-plus/icons-vue'
import { apiRunApi } from '../../api/apiRun'
import JsonViewer from '../../components/automation/JsonViewer.vue'

const route = useRoute()
const runId = route.params.id

const severities = ['致命', '严重', '一般', '轻微']
const user = JSON.parse(localStorage.getItem('wms_user') || '{}')
const reporterName = user.name || user.username || user.display_name || ''

const loading = ref(false)
const run = ref({})
const steps = ref([])

const detailVisible = ref(false)
const currentStep = ref(null)

const defectVisible = ref(false)
const defectStep = ref(null)
const defectForm = reactive({ title: '', severity: '一般', assignee: '' })

const statusTag = (s) => ({ '运行中': 'info', '成功': 'success', '失败': 'danger', '部分失败': 'warning' }[s] || 'info')
const stepStatusTag = (s) => ({ '通过': 'success', '失败': 'danger', '阻塞': 'warning', '跳过': 'info' }[s] || 'info')
const methodTag = (m) => ({ GET: 'success', POST: 'primary', PUT: 'warning', DELETE: 'danger', PATCH: 'warning' }[m] || 'info')
const respStatusColor = (s) => {
  const code = Number(s)
  if (!code) return 'inherit'
  if (code >= 200 && code < 300) return 'var(--success-color)'
  if (code >= 300 && code < 400) return 'var(--warning-color)'
  return 'var(--danger-color)'
}

const loadRun = async () => {
  const res = await apiRunApi.get(runId)
  run.value = res.data
}

const loadSteps = async () => {
  const res = await apiRunApi.steps(runId)
  steps.value = res.data.items
}

const loadAll = async () => {
  loading.value = true
  try {
    await Promise.all([loadRun(), loadSteps()])
  } finally {
    loading.value = false
  }
}

let timer = null
const stopPolling = () => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}
const startPolling = () => {
  stopPolling()
  timer = setInterval(async () => {
    await loadRun()
    await loadSteps()
    if (run.value.status !== '运行中') stopPolling()
  }, 3000)
}

const openDetail = (row) => {
  currentStep.value = row
  detailVisible.value = true
}

const openDefect = (row) => {
  defectStep.value = row
  defectForm.title = ''
  defectForm.severity = '一般'
  defectForm.assignee = ''
  defectVisible.value = true
}

const submitDefect = async () => {
  if (!defectForm.title) {
    ElMessage.warning('请输入缺陷标题')
    return
  }
  const res = await apiRunApi.createDefect(runId, {
    step_id: defectStep.value.id,
    title: defectForm.title,
    severity: defectForm.severity,
    reporter: reporterName,
    assignee: defectForm.assignee,
  })
  ElMessage.success(`缺陷已提交：${res.data.defect_no}`)
  defectVisible.value = false
}

const handleExport = async (format) => {
  const res = await apiRunApi.exportRun(runId, format)
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `run_${run.value.run_no || runId}.${format === 'html' ? 'html' : 'csv'}`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}

onMounted(async () => {
  await loadAll()
  if (run.value.status === '运行中') startPolling()
})

onBeforeUnmount(stopPolling)
</script>

<style scoped>
.header-main {
  display: flex;
  align-items: center;
  gap: 12px;
}
.run-name {
  color: var(--text-secondary);
  font-size: 13px;
}
.req-url {
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  color: var(--text-regular);
}
.detail-section {
  margin-top: 16px;
}
.detail-title {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 8px;
  padding-left: 8px;
  border-left: 3px solid var(--primary-color);
}
</style>
