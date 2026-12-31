<template>
  <div class="page-container" v-loading="loading">
    <div class="page-header">
      <h2>测试报告</h2>
      <div>
        <el-button v-if="canVisit(auth.user, '/plans')" @click="$router.push('/plans')">返回计划</el-button>
        <el-button v-if="canRequest(auth.user, 'GET', `/api/reports/plan/${planId}/export`)" type="primary" :icon="Download" @click="handleExport">导出报告</el-button>
      </div>
    </div>

    <el-card style="margin-bottom: 16px;" v-if="report.plan">
      <el-descriptions :column="4" border>
        <el-descriptions-item label="计划编号">{{ report.plan.plan_no }}</el-descriptions-item>
        <el-descriptions-item label="计划名称">{{ report.plan.name }}</el-descriptions-item>
        <el-descriptions-item label="版本">{{ report.plan.version }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ report.plan.owner }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <div class="kpi-grid" v-if="report.summary" style="grid-template-columns: repeat(4, 1fr);">
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #409eff, #66b1ff)">
          <el-icon size="22"><Document /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value">{{ report.summary.total }}</div>
          <div class="kpi-label">用例总数</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #67c23a, #85ce61)">
          <el-icon size="22"><CircleCheck /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--success-color)">{{ report.summary.passed }}</div>
          <div class="kpi-label">通过</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #f56c6c, #f78989)">
          <el-icon size="22"><CircleClose /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--danger-color)">{{ report.summary.failed }}</div>
          <div class="kpi-label">失败</div>
        </div>
      </div>
      <div class="kpi-card">
        <div class="kpi-icon" style="background: linear-gradient(135deg, #e6a23c, #ebb563)">
          <el-icon size="22"><TrendCharts /></el-icon>
        </div>
        <div class="kpi-content">
          <div class="kpi-value" style="color: var(--primary-color)">{{ report.summary.pass_rate }}%</div>
          <div class="kpi-label">通过率</div>
        </div>
      </div>
    </div>

    <el-card style="margin: 16px 0;" v-if="report.by_module && report.by_module.length">
      <template #header><span style="font-weight:600;">按模块统计</span></template>
      <el-table :data="report.by_module" border fit>
        <el-table-column prop="wms_module" label="WMS模块" width="120" align="center" />
        <el-table-column prop="total" label="总数" width="80" align="center" />
        <el-table-column prop="passed" label="通过" width="80" align="center" />
        <el-table-column prop="failed" label="失败" width="80" align="center" />
        <el-table-column prop="blocked" label="阻塞" width="80" align="center" />
        <el-table-column prop="pending" label="未执行" width="90" align="center" />
      </el-table>
    </el-card>

    <el-card style="margin-bottom: 16px;" v-if="report.defects && report.defects.length">
      <template #header><span style="font-weight:600;">缺陷清单 ({{ report.defects.length }})</span></template>
      <el-table :data="report.defects" border fit>
        <el-table-column prop="defect_no" label="缺陷编号" width="140" align="center" />
        <el-table-column prop="title" label="缺陷标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="severity" label="严重等级" width="100" align="center" />
        <el-table-column prop="status" label="状态" width="100" align="center" />
        <el-table-column prop="assignee" label="指派给" width="120" align="center" />
      </el-table>
    </el-card>

    <el-card v-if="report.detail && report.detail.length">
      <template #header><span style="font-weight:600;">执行明细</span></template>
      <el-table :data="report.detail" border fit>
        <el-table-column prop="case_no" label="用例编号" width="130" align="center" />
        <el-table-column prop="case_title" label="用例标题" min-width="180" show-overflow-tooltip />
        <el-table-column prop="wms_module" label="模块" width="80" align="center" />
        <el-table-column prop="priority" label="优先级" width="70" align="center" />
        <el-table-column prop="execution_status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="execTag(row.execution_status)" size="small">{{ row.execution_status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="executor" label="执行人" width="90" align="center" />
        <el-table-column prop="actual_result" label="实际结果" min-width="180" show-overflow-tooltip />
        <el-table-column prop="executed_at" label="执行时间" width="160" align="center" />
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { Download } from '@element-plus/icons-vue'
import { useAuthStore } from '../../stores/auth'
import { canVisit, canRequest } from '../../security/access'
const auth = useAuthStore()
import { ElMessage } from 'element-plus'
import { reportApi } from '../../api/report'

const route = useRoute()
const planId = route.params.planId
const loading = ref(false)
const report = reactive({ plan: null, summary: null, by_module: [], defects: [], detail: [] })

const execTag = (s) => ({ '通过': 'success', '失败': 'danger', '阻塞': 'warning', '跳过': 'info', '未执行': 'primary' }[s] || 'primary')

const loadReport = async () => {
  loading.value = true
  try {
    const res = await reportApi.get(planId)
    Object.assign(report, res.data)
  } finally {
    loading.value = false
  }
}

const handleExport = async () => {
  const res = await reportApi.export(planId)
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `report_plan_${planId}.xlsx`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('报告导出成功')
}

onMounted(loadReport)
</script>
