<template>
  <div class="page-container">
    <div class="page-header">
      <h2>测试计划</h2>
      <div class="page-header-right">
        <EnvSelector />
        <el-button v-if="can('POST', '/api/test-plans')" type="primary" :icon="Plus" @click="showCreate = true">新建计划</el-button>
      </div>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 140px" @change="loadData">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
    </div>

    <div class="table-card">
      <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
        <el-table-column prop="plan_no" label="计划编号" width="140" align="center" />
        <el-table-column prop="name" label="计划名称" min-width="200" show-overflow-tooltip />
        <el-table-column prop="wms_module" label="WMS模块" width="100" align="center" />
        <el-table-column prop="version" label="版本" width="100" align="center" />
        <el-table-column prop="status" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTag(row.status)" size="small">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="start_date" label="开始日期" width="110" align="center" />
        <el-table-column prop="end_date" label="结束日期" width="110" align="center" />
        <el-table-column prop="owner" label="负责人" width="90" align="center" />
        <el-table-column label="操作" width="240" align="center" fixed="right">
          <template #default="{ row }">
            <el-button v-if="can('GET', `/api/test-plans/${row.id}`)" size="small" @click="$router.push(`/plans/${row.id}`)">详情</el-button>
            <el-button v-if="can('GET', '/api/executions')" size="small" type="success" @click="$router.push(`/executions/${row.id}`)">执行</el-button>
            <el-button v-if="can('GET', `/api/reports/plan/${row.id}`)" size="small" type="warning" @click="$router.push(`/reports/${row.id}`)">报告</el-button>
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

    <el-dialog v-model="showCreate" title="新建测试计划" width="600px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="计划名称" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="WMS模块">
              <el-select v-model="form.wms_module" clearable style="width: 100%">
                <el-option v-for="m in modules" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="版本号">
              <el-input v-model="form.version" placeholder="如 V2.1" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="开始日期">
              <el-date-picker v-model="form.start_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="结束日期">
              <el-date-picker v-model="form.end_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="负责人">
          <el-input v-model="form.owner" style="width: 200px" />
        </el-form-item>
        <el-form-item label="关联用例">
          <el-select v-model="form.case_ids" multiple filterable placeholder="选择用例" style="width: 100%">
            <el-option v-for="c in caseOptions" :key="c.id" :label="c.case_no + ' ' + c.title" :value="c.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button v-if="can('POST', '/api/test-plans')" type="primary" @click="handleCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, onMounted } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { planApi } from '../../api/plan'
import { caseApi } from '../../api/case'
import PaginationBar from '../../components/common/PaginationBar.vue'
import EnvSelector from '../../components/common/EnvSelector.vue'

const modules = ['入库', '出库', '盘点', '调拨', '库存']
const statuses = ['待执行', '执行中', '已完成', '已挂起']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ status: '' })
const pagination = reactive({ page: 1, size: 20, total: 0 })
const showCreate = ref(false)
const caseOptions = ref([])
const form = reactive({ name: '', wms_module: '', version: '', start_date: '', end_date: '', owner: '', case_ids: [] })

const statusTag = (s) => ({ '待执行': 'info', '执行中': 'warning', '已完成': 'success', '已挂起': 'danger' }[s] || 'primary')

const loadData = async () => {
  loading.value = true
  try {
    const res = await planApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const loadCases = async () => {
  const res = await caseApi.list({ page: 1, size: 500 })
  caseOptions.value = res.data.items
}

const handleCreate = async () => {
  if (!form.name) {
    ElMessage.warning('请输入计划名称')
    return
  }
  await planApi.create({ ...form })
  ElMessage.success('创建成功')
  showCreate.value = false
  Object.assign(form, { name: '', wms_module: '', version: '', start_date: '', end_date: '', owner: '', case_ids: [] })
  loadData()
}

onMounted(() => {
  loadData()
  loadCases()
})
</script>
