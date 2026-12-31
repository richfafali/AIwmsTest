<template>
  <div class="page-container">
    <div class="page-header">
      <h2>测试用例管理</h2>
      <div class="page-header-right">
        <EnvSelector />
        <el-button v-if="can('POST', '/api/test-cases')" type="primary" :icon="Plus" @click="$router.push('/cases/new')">新建用例</el-button>
        <el-upload v-if="can('POST', '/api/test-cases/import')" :show-file-list="false" :before-upload="handleImport" accept=".xlsx">
          <el-button :icon="Upload">导入</el-button>
        </el-upload>
        <el-dropdown v-if="can('GET', '/api/test-cases/export')" @command="handleExport">
          <el-button :icon="Download">导出<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="xlsx">导出 Excel</el-dropdown-item>
              <el-dropdown-item command="json">导出 JSON</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.wms_module" placeholder="WMS模块" clearable style="width: 140px">
        <el-option v-for="m in modules" :key="m" :label="m" :value="m" />
      </el-select>
      <el-select v-model="filters.priority" placeholder="优先级" clearable style="width: 120px">
        <el-option v-for="p in priorities" :key="p" :label="p" :value="p" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 120px">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
      <el-input v-model="filters.keyword" placeholder="编号/标题" clearable style="width: 200px" @keyup.enter="loadData" />
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
        <el-table-column prop="case_no" label="用例编号" width="140" align="center" />
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="wms_module" label="WMS模块" width="100" align="center" />
        <el-table-column prop="sub_module" label="子模块" width="120" align="center" />
        <el-table-column prop="case_type" label="类型" width="80" align="center" />
        <el-table-column prop="priority" label="优先级" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="priorityTag(row.priority)" size="small">{{ row.priority }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === '已发布' ? 'success' : 'info'" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="creator" label="创建人" width="90" align="center" />
        <el-table-column label="操作" width="150" align="center" fixed="right">
          <template #default="{ row }">
            <el-button v-if="can('PUT', `/api/test-cases/${row.id}`) && can('GET', `/api/test-cases/${row.id}`)" size="small" @click="$router.push(`/cases/${row.id}/edit`)">编辑</el-button>
            <el-button v-if="can('DELETE', `/api/test-cases/${row.id}`)" size="small" type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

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
import { Plus, Upload, Download, ArrowDown, Search, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { caseApi } from '../../api/case'
import PaginationBar from '../../components/common/PaginationBar.vue'
import EnvSelector from '../../components/common/EnvSelector.vue'

const modules = ['入库', '出库', '盘点', '调拨', '库存']
const priorities = ['P0', 'P1', 'P2', 'P3']
const statuses = ['草稿', '评审中', '已发布', '废弃']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ wms_module: '', priority: '', status: '', keyword: '' })
const pagination = reactive({ page: 1, size: 20, total: 0 })

const priorityTag = (p) => ({ P0: 'danger', P1: 'warning', P2: 'primary', P3: 'info' }[p] || 'primary')

const loadData = async () => {
  loading.value = true
  try {
    const res = await caseApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  Object.assign(filters, { wms_module: '', priority: '', status: '', keyword: '' })
  pagination.page = 1
  loadData()
}

const handleDelete = async (row) => {
  await ElMessageBox.confirm(`确定删除用例「${row.title}」？`, '提示', { type: 'warning' })
  await caseApi.delete(row.id)
  ElMessage.success('删除成功')
  loadData()
}

const handleExport = async (format) => {
  const res = await caseApi.exportCases({ ...filters, format })
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = format === 'json' ? 'test_cases.json' : 'test_cases.xlsx'
  a.click()
  URL.revokeObjectURL(url)
}

const handleImport = async (file) => {
  try {
    const res = await caseApi.importCases(file)
    ElMessage.success(res.message)
    loadData()
  } catch (e) {
    // handled by interceptor
  }
  return false
}

onMounted(loadData)
</script>
