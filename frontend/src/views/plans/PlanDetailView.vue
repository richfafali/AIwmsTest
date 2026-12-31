<template>
  <div class="page-container">
    <div class="page-header">
      <h2>计划详情</h2>
      <div>
        <el-button v-if="can('GET', '/api/test-plans')" @click="$router.push('/plans')">返回</el-button>
        <el-button type="success" @click="$router.push(`/executions/${planId}`)" v-if="(plan.status !== '待执行' || linkedCases.length) && can('GET', '/api/executions')">进入执行</el-button>
        <el-button v-if="can('GET', `/api/reports/plan/${planId}`)" type="warning" @click="$router.push(`/reports/${planId}`)">查看报告</el-button>
        <el-button type="primary" @click="handleStart" v-if="plan.status === '待执行' && can('POST', `/api/test-plans/${planId}/start`)">启动计划</el-button>
      </div>
    </div>

    <el-card style="margin-bottom: 16px;">
      <el-descriptions :column="4" border>
        <el-descriptions-item label="计划编号">{{ plan.plan_no }}</el-descriptions-item>
        <el-descriptions-item label="计划名称">{{ plan.name }}</el-descriptions-item>
        <el-descriptions-item label="WMS模块">{{ plan.wms_module }}</el-descriptions-item>
        <el-descriptions-item label="版本">{{ plan.version }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusTag(plan.status)" size="small">{{ plan.status }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="开始日期">{{ plan.start_date }}</el-descriptions-item>
        <el-descriptions-item label="结束日期">{{ plan.end_date }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ plan.owner }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card>
      <div style="display: flex; justify-content: space-between; margin-bottom: 12px;">
        <span style="font-weight: 600;">关联用例 ({{ linkedCases.length }})</span>
        <el-button v-if="can('POST', `/api/test-plans/${planId}/cases`)" type="primary" size="small" @click="showAdd = true">添加用例</el-button>
      </div>
      <el-table :data="linkedCases" border fit style="width: 100%">
        <el-table-column prop="case_no" label="用例编号" width="140" align="center" />
        <el-table-column prop="title" label="用例标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="wms_module" label="模块" width="90" align="center" />
        <el-table-column prop="priority" label="优先级" width="80" align="center" />
        <el-table-column label="操作" width="100" align="center">
          <template #default="{ row }">
            <el-button v-if="can('DELETE', `/api/test-plans/${planId}/cases/${row.id}`)" size="small" type="danger" @click="handleRemove(row)">移除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="showAdd" title="添加用例到计划" width="700px">
      <el-table :data="availableCases" border @selection-change="handleSel" ref="addTableRef">
        <el-table-column type="selection" width="50" />
        <el-table-column prop="case_no" label="用例编号" width="140" />
        <el-table-column prop="title" label="标题" />
        <el-table-column prop="wms_module" label="模块" width="90" />
        <el-table-column prop="priority" label="优先级" width="80" />
      </el-table>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button v-if="can('POST', `/api/test-plans/${planId}/cases`)" type="primary" @click="handleAdd">添加选中</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { planApi } from '../../api/plan'
import { caseApi } from '../../api/case'

const route = useRoute()
const planId = route.params.id

const plan = reactive({})
const linkedCases = ref([])
const showAdd = ref(false)
const availableCases = ref([])
const selected = ref([])
const linkedIds = ref([])

const statusTag = (s) => ({ '待执行': 'info', '执行中': 'warning', '已完成': 'success', '已挂起': 'danger' }[s] || '')

const loadPlan = async () => {
  const res = await planApi.get(planId)
  Object.assign(plan, res.data)
}

const loadLinkedCases = async () => {
  // 通过执行记录反查关联的用例
  const { execApi } = await import('../../api/execution')
  const res = await execApi.list({ plan_id: planId, page: 1, size: 500 })
  const items = res.data.items
  // 去重
  const map = new Map()
  items.forEach(i => {
    if (!map.has(i.case_id)) {
      map.set(i.case_id, { id: i.case_id, case_no: i.case_no, title: i.case_title, wms_module: i.wms_module, priority: i.priority })
    }
  })
  linkedCases.value = Array.from(map.values())
  linkedIds.value = linkedCases.value.map(c => c.id)
}

const loadAvailableCases = async () => {
  const res = await caseApi.list({ page: 1, size: 500 })
  availableCases.value = res.data.items.filter(c => !linkedIds.value.includes(c.id))
}

const handleSel = (sel) => { selected.value = sel }

const handleAdd = async () => {
  if (!selected.value.length) {
    ElMessage.warning('请选择用例')
    return
  }
  await planApi.addCases(planId, selected.value.map(c => c.id))
  ElMessage.success('添加成功')
  showAdd.value = false
  loadLinkedCases()
}

const handleRemove = async (row) => {
  await planApi.removeCase(planId, row.id)
  ElMessage.success('已移除')
  loadLinkedCases()
}

const handleStart = async () => {
  await planApi.start(planId)
  ElMessage.success('计划已启动')
  loadPlan()
}

onMounted(async () => {
  await loadPlan()
  await loadLinkedCases()
  loadAvailableCases()
})
</script>
