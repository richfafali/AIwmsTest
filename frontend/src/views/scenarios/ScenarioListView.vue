<template>
  <div class="page-container">
    <div class="page-header">
      <h2>业务场景库</h2>
      <div class="page-header-right">
        <EnvSelector />
        <el-button v-if="can('POST', '/api/scenarios')" type="primary" :icon="Plus" @click="$router.push('/scenarios/new')">新建场景</el-button>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.system" placeholder="所属系统" clearable style="width: 140px" @change="handleSystemChange">
        <el-option v-for="s in systemOptions" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select v-model="filters.wms_module" placeholder="模块" clearable style="width: 140px" @change="loadData">
        <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
      </el-select>
      <el-select v-model="filters.scenario_type" placeholder="场景类型" clearable style="width: 140px" @change="loadData">
        <el-option v-for="t in types" :key="t" :label="t" :value="t" />
      </el-select>
    </div>

    <div class="table-card">
      <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
        <el-table-column prop="scenario_no" label="场景编号" width="140" align="center" />
        <el-table-column prop="name" label="场景名称" min-width="200" show-overflow-tooltip />
        <el-table-column prop="system" label="所属系统" width="100" align="center">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ row.system }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="wms_module" label="模块" width="120" align="center" />
        <el-table-column prop="scenario_type" label="类型" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.scenario_type === '正向' ? 'success' : row.scenario_type === '异常' ? 'danger' : 'warning'" size="small">
              {{ row.scenario_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="difficulty" label="难度" width="90" align="center" />
        <el-table-column prop="estimated_duration" label="预计(分)" width="100" align="center" />
        <el-table-column prop="creator" label="创建人" width="90" align="center" />
        <el-table-column label="操作" width="220" align="center" fixed="right">
          <template #default="{ row }">
            <el-button v-if="can('GET', `/api/scenarios/${row.id}/preview-cases`)" size="small" @click="handlePreview(row)">预览用例</el-button>
            <el-button v-if="can('PUT', `/api/scenarios/${row.id}`) && can('GET', `/api/scenarios/${row.id}`)" size="small" @click="$router.push(`/scenarios/${row.id}/edit`)">编辑</el-button>
            <el-button v-if="can('DELETE', `/api/scenarios/${row.id}`)" size="small" type="danger" @click="handleDelete(row)">删除</el-button>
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

    <el-dialog v-model="previewVisible" title="场景关联用例预览" width="600px">
      <el-table :data="previewCases" border>
        <el-table-column prop="case_no" label="用例编号" width="140" />
        <el-table-column prop="title" label="用例标题" />
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, computed, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { scenarioApi } from '../../api/scenario'
import { SCENARIO_SYSTEM_LABELS, modulesOfSystem, ALL_SCENARIO_MODULES } from '../../constants/scenario'
import PaginationBar from '../../components/common/PaginationBar.vue'
import EnvSelector from '../../components/common/EnvSelector.vue'

const systemOptions = SCENARIO_SYSTEM_LABELS
const types = ['正向', '异常', '边界']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ system: '', wms_module: '', scenario_type: '' })
const moduleOptions = computed(() => filters.system ? modulesOfSystem(filters.system) : ALL_SCENARIO_MODULES)
const pagination = reactive({ page: 1, size: 20, total: 0 })
const previewVisible = ref(false)
const previewCases = ref([])

const handleSystemChange = () => {
  filters.wms_module = ''
  loadData()
}

const loadData = async () => {
  loading.value = true
  try {
    const res = await scenarioApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const handlePreview = async (row) => {
  const res = await scenarioApi.previewCases(row.id)
  previewCases.value = res.data
  previewVisible.value = true
}

const handleDelete = async (row) => {
  await ElMessageBox.confirm(`确定删除场景「${row.name}」？`, '提示', { type: 'warning' })
  await scenarioApi.delete(row.id)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(loadData)
</script>
