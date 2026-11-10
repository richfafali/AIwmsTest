<template>
  <div class="page-container">
    <div class="page-header">
      <h2>任务中心</h2>
      <div>
        <el-button type="primary" :icon="Plus" @click="openDialog()">新建任务</el-button>
      </div>
    </div>

    <div class="filter-bar">
      <el-input v-model="filters.keyword" placeholder="编号/名称" clearable style="width: 220px" @keyup.enter="loadData" />
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 120px">
        <el-option label="启用" value="启用" />
        <el-option label="停用" value="停用" />
      </el-select>
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
    </div>

    <el-table :data="tableData" border fit style="width: 100%" v-loading="loading">
      <el-table-column prop="task_no" label="任务编号" width="170" align="center" />
      <el-table-column prop="name" label="任务名称" min-width="200" show-overflow-tooltip />
      <el-table-column prop="target_type" label="目标类型" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="targetTypeTag(row.target_type)" size="small">{{ targetTypeLabel(row.target_type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="目标数量" width="90" align="center">
        <template #default="{ row }">{{ (row.target_ids || []).length }}</template>
      </el-table-column>
      <el-table-column prop="trigger_type" label="触发方式" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="triggerTag(row.trigger_type)" size="small">{{ triggerLabel(row.trigger_type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="cron_expr" label="Cron 表达式" width="150" align="center">
        <template #default="{ row }">{{ row.cron_expr || '—' }}</template>
      </el-table-column>
      <el-table-column label="启用" width="80" align="center">
        <template #default="{ row }">
          <el-switch :model-value="row.enabled === 1" @change="() => handleToggle(row)" />
        </template>
      </el-table-column>
      <el-table-column prop="last_run_at" label="最近执行" width="170" align="center">
        <template #default="{ row }">{{ row.last_run_at || '—' }}</template>
      </el-table-column>
      <el-table-column prop="last_status" label="最近状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.last_status" :type="lastStatusTag(row.last_status)" size="small">{{ row.last_status }}</el-tag>
          <span v-else>—</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="240" align="center" fixed="right">
        <template #default="{ row }">
          <el-button size="small" :icon="Edit" @click="openDialog(row)">编辑</el-button>
          <el-button size="small" type="success" :icon="VideoPlay" @click="handleRun(row)">立即执行</el-button>
          <el-button size="small" type="danger" :icon="Delete" @click="handleDelete(row)">删除</el-button>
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

    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑任务' : '新建任务'" width="620px">
      <el-form :model="form" label-width="110px">
        <el-form-item label="任务名称" required>
          <el-input v-model="form.name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="目标类型">
          <el-radio-group v-model="form.target_type" @change="onTargetTypeChange">
            <el-radio-button value="case">用例</el-radio-button>
            <el-radio-button value="flow">场景</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="目标" required>
          <el-select v-model="form.target_ids" multiple filterable placeholder="请选择目标" style="width: 100%">
            <el-option v-for="o in targetOptions" :key="o.id" :label="o.label" :value="o.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="执行环境">
          <el-select v-model="form.env_config_id" placeholder="请选择环境" clearable style="width: 100%">
            <el-option v-for="e in envs" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="触发方式">
          <el-radio-group v-model="form.trigger_type">
            <el-radio-button value="manual">手动</el-radio-button>
            <el-radio-button value="cron">定时</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="Cron 表达式" v-if="form.trigger_type === 'cron'">
          <el-input v-model="form.cron_expr" placeholder="*/5 * * * *" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.enabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="负责人">
          <el-input v-model="form.owner" placeholder="负责人" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSubmit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { Plus, Search, Refresh, Edit, Delete, VideoPlay } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { apiTaskApi } from '../../api/apiTask'
import { apiCaseApi } from '../../api/apiCase'
import { apiFlowApi } from '../../api/apiFlow'
import { envConfigApi } from '../../api/envConfig'
import PaginationBar from '../../components/common/PaginationBar.vue'

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ keyword: '', status: '' })
const pagination = reactive({ page: 1, size: 20, total: 0 })

const cases = ref([])
const flows = ref([])
const envs = ref([])

const dialogVisible = ref(false)
const form = reactive({
  id: null,
  name: '',
  target_type: 'case',
  target_ids: [],
  env_config_id: null,
  trigger_type: 'manual',
  cron_expr: '',
  enabled: 1,
  owner: '',
})

const isEdit = computed(() => !!form.id)

const caseOptions = computed(() => cases.value.map((c) => ({ id: c.id, label: `${c.case_no || c.id} ${c.title || c.name || ''}`.trim() })))
const flowOptions = computed(() => flows.value.map((f) => ({ id: f.id, label: `${f.flow_no || f.scenario_no || f.id} ${f.name || ''}`.trim() })))
const targetOptions = computed(() => (form.target_type === 'case' ? caseOptions.value : flowOptions.value))

const targetTypeTag = (t) => ({ case: 'primary', flow: 'warning' }[t] || 'info')
const targetTypeLabel = (t) => ({ case: '用例', flow: '场景' }[t] || t)
const triggerTag = (t) => (t === 'cron' ? 'warning' : 'info')
const triggerLabel = (t) => ({ manual: '手动', cron: '定时' }[t] || t)
const lastStatusTag = (s) => ({ '运行中': 'info', '成功': 'success', '失败': 'danger', '部分失败': 'warning' }[s] || 'info')

const loadData = async () => {
  loading.value = true
  try {
    const res = await apiTaskApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const loadOptions = async () => {
  const [caseRes, flowRes, envRes] = await Promise.all([
    apiCaseApi.list({ size: 500 }),
    apiFlowApi.list({ size: 500 }),
    envConfigApi.list({ size: 500 }),
  ])
  cases.value = caseRes.data.items || []
  flows.value = flowRes.data.items || []
  envs.value = envRes.data.items || []
}

const resetFilters = () => {
  Object.assign(filters, { keyword: '', status: '' })
  pagination.page = 1
  loadData()
}

const onTargetTypeChange = () => {
  form.target_ids = []
}

const openDialog = (row) => {
  if (row) {
    Object.assign(form, {
      id: row.id,
      name: row.name,
      target_type: row.target_type,
      target_ids: [...(row.target_ids || [])],
      env_config_id: row.env_config_id,
      trigger_type: row.trigger_type,
      cron_expr: row.cron_expr || '',
      enabled: row.enabled,
      owner: row.owner || '',
    })
  } else {
    Object.assign(form, {
      id: null,
      name: '',
      target_type: 'case',
      target_ids: [],
      env_config_id: null,
      trigger_type: 'manual',
      cron_expr: '',
      enabled: 1,
      owner: '',
    })
  }
  dialogVisible.value = true
}

const handleSubmit = async () => {
  if (!form.name) {
    ElMessage.warning('请输入任务名称')
    return
  }
  if (!form.target_ids.length) {
    ElMessage.warning('请选择目标')
    return
  }
  const payload = {
    name: form.name,
    target_type: form.target_type,
    target_ids: form.target_ids,
    env_config_id: form.env_config_id,
    trigger_type: form.trigger_type,
    cron_expr: form.trigger_type === 'cron' ? form.cron_expr : '',
    enabled: form.enabled,
    owner: form.owner,
  }
  if (isEdit.value) {
    await apiTaskApi.update(form.id, payload)
  } else {
    await apiTaskApi.create(payload)
  }
  ElMessage.success('保存成功')
  dialogVisible.value = false
  loadData()
}

const handleToggle = async (row) => {
  await apiTaskApi.toggle(row.id)
  ElMessage.success('状态已更新')
  loadData()
}

const handleRun = async (row) => {
  try {
    await ElMessageBox.confirm(`确定立即执行任务「${row.name}」？`, '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  await apiTaskApi.run(row.id)
  ElMessage.success('已触发执行')
  loadData()
}

const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确定删除任务「${row.name}」？`, '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  await apiTaskApi.delete(row.id)
  ElMessage.success('删除成功')
  loadData()
}

onMounted(() => {
  loadData()
  loadOptions()
})
</script>
