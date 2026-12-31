<template>
  <div class="page-container">
    <div class="page-header">
      <h2>测试执行</h2>
      <div>
        <el-button v-if="can('GET', '/api/test-plans')" @click="$router.push('/plans')">返回计划</el-button>
        <el-button v-if="can('GET', `/api/reports/plan/${planId}`)" type="warning" @click="$router.push(`/reports/${planId}`)">查看报告</el-button>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.status" placeholder="执行状态" clearable style="width: 140px" @change="loadData">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
      <el-button v-if="can('POST', '/api/executions/batch-update')" type="success" size="small" @click="handleBatch('通过')">批量通过</el-button>
      <el-button v-if="can('POST', '/api/executions/batch-update')" type="danger" size="small" @click="handleBatch('跳过')">批量跳过</el-button>
      <span style="color:#909399; font-size: 13px; margin-left: 12px;">已选 {{ selected.length }} 条</span>
    </div>

    <el-table :data="tableData" border fit style="width: 100%" v-loading="loading" @selection-change="sel => selected = sel.map(i => i.id)">
      <el-table-column type="selection" width="45" />
      <el-table-column prop="case_no" label="用例编号" width="130" align="center" />
      <el-table-column prop="case_title" label="用例标题" min-width="180" show-overflow-tooltip />
      <el-table-column prop="wms_module" label="模块" width="80" align="center" />
      <el-table-column prop="priority" label="优先级" width="70" align="center" />
      <el-table-column prop="execution_status" label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="execTag(row.execution_status)" size="small">{{ row.execution_status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="executor" label="执行人" width="90" align="center" />
      <el-table-column prop="executed_at" label="执行时间" width="160" align="center" />
      <el-table-column label="操作" width="240" align="center" fixed="right">
        <template #default="{ row }">
          <el-button v-if="can('PUT', `/api/executions/${row.id}`)" size="small" type="success" @click="quickUpdate(row, '通过')">通过</el-button>
          <el-button v-if="can('PUT', `/api/executions/${row.id}`)" size="small" type="danger" @click="openFail(row, '失败')">失败</el-button>
          <el-button v-if="can('PUT', `/api/executions/${row.id}`)" size="small" type="warning" @click="openFail(row, '阻塞')">阻塞</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="`标记为${dialogStatus}`" width="500px">
      <el-form :model="dialogForm" label-width="90px">
        <el-form-item label="执行人">
          <el-input v-model="dialogForm.executor" style="width: 200px" />
        </el-form-item>
        <el-form-item label="实际结果">
          <el-input v-model="dialogForm.actual_result" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="dialogForm.remark" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="登记缺陷" v-if="dialogStatus !== '通过'">
          <el-input v-model="dialogForm.defect_title" placeholder="缺陷标题（可选）" />
        </el-form-item>
        <el-form-item label="严重等级" v-if="dialogStatus !== '通过' && dialogForm.defect_title">
          <el-select v-model="dialogForm.defect_severity" style="width: 160px">
            <el-option v-for="s in severities" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button v-if="can('PUT', `/api/executions/${dialogForm.id}`)" type="primary" @click="submitDialog">确认</el-button>
      </template>
    </el-dialog>

    <PaginationBar
      :page="pagination.page"
      :size="pagination.size"
      :total="pagination.total"
      @update:page="(v) => { pagination.page = v; loadData() }"
      @update:size="(v) => { pagination.size = v; pagination.page = 1 }"
      @change="loadData"
    />
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { execApi } from '../../api/execution'
import PaginationBar from '../../components/common/PaginationBar.vue'

const route = useRoute()
const planId = route.params.planId

const statuses = ['未执行', '通过', '失败', '阻塞', '跳过']
const severities = ['致命', '严重', '一般', '轻微']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ status: '' })
const selected = ref([])
const pagination = reactive({ page: 1, size: 20, total: 0 })

const dialogVisible = ref(false)
const dialogStatus = ref('失败')
const dialogForm = reactive({ id: null, executor: '', actual_result: '', remark: '', defect_title: '', defect_severity: '一般' })

const execTag = (s) => ({ '通过': 'success', '失败': 'danger', '阻塞': 'warning', '跳过': 'info', '未执行': 'primary' }[s] || 'primary')

const loadData = async () => {
  loading.value = true
  try {
    const res = await execApi.list({
      plan_id: planId,
      status: filters.status,
      page: pagination.page,
      size: pagination.size,
    })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const quickUpdate = async (row, status) => {
  await execApi.update(row.id, { execution_status: status, executor: row.executor || '当前用户' })
  ElMessage.success(`已标记为${status}`)
  loadData()
}

const openFail = (row, status) => {
  dialogStatus.value = status
  dialogForm.id = row.id
  dialogForm.executor = row.executor || ''
  dialogForm.actual_result = row.actual_result || ''
  dialogForm.remark = row.remark || ''
  dialogForm.defect_title = ''
  dialogForm.defect_severity = '一般'
  dialogVisible.value = true
}

const submitDialog = async () => {
  await execApi.update(dialogForm.id, {
    execution_status: dialogStatus.value,
    executor: dialogForm.executor,
    actual_result: dialogForm.actual_result,
    remark: dialogForm.remark,
    defect_title: dialogForm.defect_title || null,
    defect_severity: dialogForm.defect_severity,
  })
  ElMessage.success(`已标记为${dialogStatus.value}`)
  dialogVisible.value = false
  loadData()
}

const handleBatch = async (status) => {
  if (!selected.value.length) {
    ElMessage.warning('请先选择用例')
    return
  }
  await execApi.batchUpdate({ ids: selected.value, execution_status: status })
  ElMessage.success('批量更新成功')
  loadData()
}

onMounted(loadData)
</script>
