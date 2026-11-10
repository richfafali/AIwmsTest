<template>
  <div class="page-container">
    <div class="page-header">
      <h2>接口用例</h2>
      <div>
        <el-button type="primary" :icon="Plus" @click="$router.push('/automation/cases/new')">新建用例</el-button>
        <el-upload :show-file-list="false" :before-upload="handleImport" accept=".json">
          <el-button :icon="Upload" style="margin-left: 8px">导入</el-button>
        </el-upload>
        <el-dropdown style="margin-left: 8px" @command="handleExport">
          <el-button :icon="Download">导出<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="json">导出 JSON</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.system_name" placeholder="所属系统" clearable style="width: 140px" @change="onSystemChange">
        <el-option v-for="s in SCENARIO_SYSTEMS" :key="s.label" :label="s.label" :value="s.label" />
      </el-select>
      <el-select v-model="filters.module" placeholder="模块" clearable style="width: 150px">
        <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 120px">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select v-model="filters.priority" placeholder="优先级" clearable style="width: 120px">
        <el-option v-for="p in priorities" :key="p" :label="p" :value="p" />
      </el-select>
      <el-input v-model="filters.keyword" placeholder="编号/名称/URL" clearable style="width: 200px" @keyup.enter="loadData" />
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
    </div>

    <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
      <el-table-column prop="case_no" label="用例编号" width="150" align="center" />
      <el-table-column prop="name" label="用例名称" min-width="200" show-overflow-tooltip />
      <el-table-column prop="system_name" label="所属系统" width="100" align="center" />
      <el-table-column prop="module" label="模块" width="120" align="center" />
      <el-table-column prop="method" label="方法" width="90" align="center">
        <template #default="{ row }">
          <el-tag size="small">{{ row.method }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="url" label="URL" min-width="220" show-overflow-tooltip />
      <el-table-column prop="priority" label="优先级" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="priorityTag(row.priority)" size="small">{{ row.priority }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="creator" label="创建人" width="90" align="center" />
      <el-table-column label="操作" width="240" align="center" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/automation/cases/${row.id}/edit`)">编辑</el-button>
          <el-button size="small" @click="handleCopy(row)">复制</el-button>
          <el-button size="small" type="primary" @click="handleRun(row)">执行</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <PaginationBar
      :page="pagination.page"
      :size="pagination.size"
      :total="pagination.total"
      @update:page="(v) => { pagination.page = v; loadData() }"
      @update:size="(v) => { pagination.size = v; pagination.page = 1 }"
      @change="loadData"
    />

    <el-dialog v-model="runVisible" title="执行结果" width="840px">
      <template v-if="runResult && runResult.step">
        <el-descriptions :column="3" border size="small" style="margin-bottom: 12px">
          <el-descriptions-item label="执行结果">
            <el-tag :type="runResult.step.status === '通过' ? 'success' : 'danger'" size="small">
              {{ runResult.step.status }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="状态码">{{ runResult.step.resp_status }}</el-descriptions-item>
          <el-descriptions-item label="耗时">{{ runResult.step.resp_time_ms }} ms</el-descriptions-item>
        </el-descriptions>
        <el-alert
          v-if="runResult.step.failure_reason"
          :title="runResult.step.failure_reason"
          type="error"
          show-icon
          :closable="false"
          style="margin-bottom: 12px"
        />
        <el-table :data="runResult.step.assert_results || []" border size="small" style="margin-bottom: 12px">
          <el-table-column prop="type" label="类型" width="110" />
          <el-table-column prop="target" label="字段" min-width="120" show-overflow-tooltip />
          <el-table-column prop="operator" label="操作符" width="110" />
          <el-table-column prop="expected" label="期望" min-width="120" show-overflow-tooltip />
          <el-table-column prop="actual" label="实际" min-width="120" show-overflow-tooltip />
          <el-table-column label="结果" width="80" align="center">
            <template #default="{ row }">
              <el-tag :type="row.pass ? 'success' : 'danger'" size="small">{{ row.pass ? '通过' : '失败' }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
        <div class="resp-label">响应体</div>
        <JsonViewer :value="runResult.step.resp_body" />
      </template>
      <el-empty v-else description="无执行结果" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { Plus, Upload, Download, ArrowDown, Search, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { apiCaseApi } from '../../api/apiCase'
import PaginationBar from '../../components/common/PaginationBar.vue'
import JsonViewer from '../../components/automation/JsonViewer.vue'
import { SCENARIO_SYSTEMS, modulesOfSystem, ALL_SCENARIO_MODULES } from '../../constants/scenario'

const priorities = ['P0', 'P1', 'P2', 'P3']
const statuses = ['草稿', '已生效', '废弃']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ system_name: '', module: '', status: '', priority: '', keyword: '' })
const pagination = reactive({ page: 1, size: 20, total: 0 })

const runVisible = ref(false)
const runResult = ref(null)

const moduleOptions = computed(() =>
  filters.system_name ? modulesOfSystem(filters.system_name) : ALL_SCENARIO_MODULES
)

const priorityTag = (p) => ({ P0: 'danger', P1: 'warning', P2: 'primary', P3: 'info' }[p] || 'primary')
const statusTag = (s) => ({ 草稿: 'info', 已生效: 'success', 废弃: 'danger' }[s] || 'info')

const loadData = async () => {
  loading.value = true
  try {
    const res = await apiCaseApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  Object.assign(filters, { system_name: '', module: '', status: '', priority: '', keyword: '' })
  pagination.page = 1
  loadData()
}

const onSystemChange = () => {
  if (!moduleOptions.value.includes(filters.module)) filters.module = ''
}

const handleCopy = async (row) => {
  const res = await apiCaseApi.copy(row.id)
  ElMessage.success(res.message || '复制成功')
  loadData()
}

const handleDelete = async (row) => {
  await ElMessageBox.confirm(`确定删除用例「${row.name}」？`, '提示', { type: 'warning' })
  await apiCaseApi.delete(row.id)
  ElMessage.success('删除成功')
  loadData()
}

const handleRun = async (row) => {
  const res = await apiCaseApi.run(row.id)
  runResult.value = res.data
  runVisible.value = true
}

const handleExport = async () => {
  const res = await apiCaseApi.exportCases({ ...filters })
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'api_cases.json'
  a.click()
  URL.revokeObjectURL(url)
}

const handleImport = async (file) => {
  try {
    const res = await apiCaseApi.importCases(file)
    ElMessage.success(res.message || '导入成功')
    loadData()
  } catch (e) {
    // handled by interceptor
  }
  return false
}

onMounted(loadData)
</script>

<style scoped>
.resp-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-regular, #606266);
  margin-bottom: 8px;
}
</style>
