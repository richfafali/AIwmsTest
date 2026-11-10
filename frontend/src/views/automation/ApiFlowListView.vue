<template>
  <div class="page-container">
    <div class="page-header">
      <h2>接口场景编排</h2>
      <el-button type="primary" :icon="Plus" @click="$router.push('/automation/flows/new')">新建场景</el-button>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.system_name" placeholder="所属系统" clearable style="width: 140px" @change="handleSystemChange">
        <el-option v-for="s in systemOptions" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select v-model="filters.module" placeholder="模块" clearable style="width: 140px" @change="loadData">
        <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 140px" @change="loadData">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
      <el-input v-model="filters.keyword" placeholder="编号/名称" clearable style="width: 200px" @keyup.enter="loadData" />
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
    </div>

    <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
      <el-table-column prop="flow_no" label="场景编号" width="140" align="center" />
      <el-table-column prop="name" label="场景名称" min-width="180" show-overflow-tooltip />
      <el-table-column prop="system_name" label="所属系统" width="100" align="center">
        <template #default="{ row }">
          <el-tag size="small" effect="plain">{{ row.system_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="module" label="模块" width="120" align="center" />
      <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
      <el-table-column prop="status" label="状态" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="creator" label="创建人" width="90" align="center" />
      <el-table-column label="操作" width="240" align="center" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="$router.push(`/automation/flows/${row.id}/edit`)">编辑</el-button>
          <el-button size="small" @click="handleCopy(row)">复制</el-button>
          <el-button size="small" type="success" @click="handleRun(row)">执行</el-button>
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
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { apiFlowApi } from '../../api/apiFlow'
import { SCENARIO_SYSTEM_LABELS, modulesOfSystem, ALL_SCENARIO_MODULES } from '../../constants/scenario'
import PaginationBar from '../../components/common/PaginationBar.vue'

const router = useRouter()
const systemOptions = SCENARIO_SYSTEM_LABELS
const statuses = ['草稿', '已生效', '废弃']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ system_name: '', module: '', status: '', keyword: '' })
const moduleOptions = computed(() => filters.system_name ? modulesOfSystem(filters.system_name) : ALL_SCENARIO_MODULES)
const pagination = reactive({ page: 1, size: 20, total: 0 })

const statusTag = (s) => ({ '草稿': 'info', '已生效': 'success', '废弃': 'danger' }[s] || 'primary')

const handleSystemChange = () => {
  filters.module = ''
  loadData()
}

const loadData = async () => {
  loading.value = true
  try {
    const res = await apiFlowApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  Object.assign(filters, { system_name: '', module: '', status: '', keyword: '' })
  pagination.page = 1
  loadData()
}

const handleCopy = async (row) => {
  await apiFlowApi.copy(row.id)
  ElMessage.success('复制成功')
  loadData()
}

const handleRun = async (row) => {
  const res = await apiFlowApi.run(row.id)
  ElMessage.success('已开始执行')
  router.push(`/automation/runs/${res.data.run_id}`)
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确定删除接口场景「${row.name}」？`, '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  await apiFlowApi.delete(row.id)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(loadData)
</script>
