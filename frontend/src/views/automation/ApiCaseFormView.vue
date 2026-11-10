<template>
  <div class="page-container">
    <div class="page-header">
      <h2>{{ isEdit ? '编辑接口用例' : '新建接口用例' }}</h2>
      <div>
        <el-button :icon="ArrowLeft" @click="$router.push('/automation/cases')">返回</el-button>
        <el-button type="primary" :icon="Check" @click="handleSave">保存</el-button>
      </div>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="用例名称" required>
              <el-input v-model="form.name" placeholder="请输入用例名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="用例编号" v-if="isEdit">
              <el-input v-model="form.case_no" disabled />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="所属系统">
              <el-select v-model="form.system_name" style="width: 100%" @change="onSystemChange">
                <el-option v-for="s in SCENARIO_SYSTEMS" :key="s.label" :label="s.label" :value="s.label" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="模块">
              <el-select v-model="form.module" clearable style="width: 100%">
                <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="优先级">
              <el-select v-model="form.priority" style="width: 100%">
                <el-option v-for="p in priorities" :key="p" :label="p" :value="p" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="请求方式">
              <el-select v-model="form.method" style="width: 100%">
                <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="请求 URL" required>
              <el-input v-model="form.url" placeholder="相对路径，如 /api/order/create" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="环境">
              <el-select v-model="form.env_config_id" clearable style="width: 100%">
                <el-option v-for="e in envs" :key="e.id" :label="e.name" :value="e.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标签">
          <el-input v-model="tagsInput" placeholder="多个标签用英文逗号分隔" style="max-width: 480px" />
        </el-form-item>

        <el-tabs v-model="activeTab">
          <el-tab-pane label="请求参数" name="request">
            <el-form-item label="Params">
              <KeyValueEditor v-model="form.params" />
            </el-form-item>
            <el-form-item label="Headers">
              <KeyValueEditor v-model="form.headers" />
            </el-form-item>
            <el-form-item label="请求体类型">
              <el-radio-group v-model="form.body_type">
                <el-radio-button v-for="b in bodyTypes" :key="b.value" :label="b.value">{{ b.label }}</el-radio-button>
              </el-radio-group>
            </el-form-item>
            <el-form-item v-if="form.body_type === 'json' || form.body_type === 'raw'" label="请求体">
              <el-input v-model="form.body" type="textarea" :rows="8" placeholder="请求体内容" />
            </el-form-item>
            <el-form-item v-else-if="form.body_type === 'form' || form.body_type === 'x-www-form'" label="表单参数">
              <KeyValueEditor v-model="form.form_data" />
            </el-form-item>
            <el-form-item v-else-if="form.body_type === 'binary'" label="上传字段">
              <el-input v-model="form.file_field" placeholder="默认 file" style="max-width: 320px" />
            </el-form-item>
          </el-tab-pane>

          <el-tab-pane label="断言" name="assert">
            <AssertionEditor v-model="form.assert_rules" />
          </el-tab-pane>

          <el-tab-pane label="提取变量" name="extract">
            <div v-for="(row, idx) in form.extract_rules" :key="idx" class="extract-row">
              <el-input v-model="row.name" placeholder="变量名" style="width: 200px" />
              <el-input v-model="row.path" placeholder="JSON 路径，如 data.orderNo" style="width: 320px" />
              <el-button :icon="Delete" circle size="small" type="danger" plain @click="removeExtract(idx)" />
            </div>
            <el-button :icon="Plus" size="small" @click="addExtract">添加变量</el-button>
          </el-tab-pane>

          <el-tab-pane label="前置/后置" name="hooks">
            <el-form-item label="前置条件">
              <el-input v-model="form.pre_condition" type="textarea" :rows="2" placeholder="前置条件说明" />
            </el-form-item>
            <el-form-item label="后置动作">
              <el-input v-model="form.post_action" type="textarea" :rows="2" placeholder="后置动作说明" />
            </el-form-item>
            <el-form-item label="前置脚本">
              <el-input v-model="form.pre_script" type="textarea" :rows="4" placeholder="请求前执行的脚本" />
            </el-form-item>
            <el-form-item label="后置脚本">
              <el-input v-model="form.post_script" type="textarea" :rows="4" placeholder="响应后执行的脚本" />
            </el-form-item>
          </el-tab-pane>

          <el-tab-pane label="数据集" name="dataset" :disabled="!isEdit">
            <div v-if="isEdit">
              <el-button :icon="Plus" size="small" style="margin-bottom: 12px" @click="openDatasetDialog">新增数据集</el-button>
              <el-table :data="datasets" v-loading="dsLoading" border style="width: 100%">
                <el-table-column prop="name" label="名称" width="200" />
                <el-table-column label="参数行" min-width="320" show-overflow-tooltip>
                  <template #default="{ row }">{{ formatRows(row.rows) }}</template>
                </el-table-column>
                <el-table-column prop="created_at" label="创建时间" width="180" align="center" />
                <el-table-column label="操作" width="100" align="center">
                  <template #default="{ row }">
                    <el-button size="small" type="danger" @click="handleDeleteDataset(row)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
            <el-empty v-else description="保存用例后可管理数据集" />
          </el-tab-pane>
        </el-tabs>
      </el-form>
    </el-card>

    <el-dialog v-model="dsVisible" title="新增数据集" width="520px">
      <el-form :model="dsForm" label-width="80px">
        <el-form-item label="名称">
          <el-input v-model="dsForm.name" placeholder="数据集名称" />
        </el-form-item>
        <el-form-item label="参数行">
          <el-input
            v-model="dsForm.rows"
            type="textarea"
            :rows="8"
            placeholder='JSON 数组，如 [{"orderNo":"A001"},{"orderNo":"A002"}]'
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dsVisible = false">取消</el-button>
        <el-button type="primary" :loading="dsSaving" @click="handleAddDataset">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, Check, Plus, Delete } from '@element-plus/icons-vue'
import KeyValueEditor from '../../components/automation/KeyValueEditor.vue'
import AssertionEditor from '../../components/automation/AssertionEditor.vue'
import { apiCaseApi } from '../../api/apiCase'
import { envConfigApi } from '../../api/envConfig'
import { SCENARIO_SYSTEMS, modulesOfSystem } from '../../constants/scenario'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)

const methods = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']
const priorities = ['P0', 'P1', 'P2', 'P3']
const statuses = ['草稿', '已生效', '废弃']
const bodyTypes = [
  { value: '', label: '无' },
  { value: 'json', label: 'JSON' },
  { value: 'form', label: 'form-data' },
  { value: 'x-www-form', label: 'x-www-form-urlencoded' },
  { value: 'raw', label: 'raw' },
  { value: 'binary', label: 'binary' },
]

const activeTab = ref('request')
const envs = ref([])
const tagsInput = ref('')

const form = reactive({
  case_no: '',
  name: '',
  system_name: 'OMS',
  module: '',
  priority: 'P2',
  status: '草稿',
  method: 'GET',
  url: '',
  env_config_id: null,
  params: [],
  headers: [],
  body_type: 'json',
  body: '',
  form_data: [],
  file_field: '',
  assert_rules: [],
  extract_rules: [],
  pre_condition: '',
  post_action: '',
  pre_script: '',
  post_script: '',
})

const moduleOptions = computed(() => modulesOfSystem(form.system_name))

const datasets = ref([])
const dsLoading = ref(false)
const dsVisible = ref(false)
const dsSaving = ref(false)
const dsForm = reactive({ name: '', rows: '' })

const loadEnvs = async () => {
  const res = await envConfigApi.list({ size: 500 })
  envs.value = res.data.items || []
}

const onSystemChange = () => {
  if (!moduleOptions.value.includes(form.module)) form.module = ''
}

const addExtract = () => form.extract_rules.push({ name: '', path: '' })
const removeExtract = (idx) => form.extract_rules.splice(idx, 1)

const formatRows = (rows) => {
  try {
    return JSON.stringify(rows)
  } catch (e) {
    return String(rows)
  }
}

const loadCase = async (id) => {
  const res = await apiCaseApi.get(id)
  const d = res.data
  Object.assign(form, {
    case_no: d.case_no,
    name: d.name,
    system_name: d.system_name || 'OMS',
    module: d.module || '',
    priority: d.priority || 'P2',
    status: d.status || '草稿',
    method: d.method || 'GET',
    url: d.url || '',
    env_config_id: d.env_config_id || null,
    params: d.params || [],
    headers: d.headers || [],
    body_type: d.body_type ?? 'json',
    body: d.body || '',
    form_data: d.form_data || [],
    file_field: d.file_field || '',
    assert_rules: d.assert_rules || [],
    extract_rules: d.extract_rules || [],
    pre_condition: d.pre_condition || '',
    post_action: d.post_action || '',
    pre_script: d.pre_script || '',
    post_script: d.post_script || '',
  })
  tagsInput.value = Array.isArray(d.tags) ? d.tags.join(',') : ''
}

const loadDatasets = async () => {
  dsLoading.value = true
  try {
    const res = await apiCaseApi.datasets(route.params.id)
    datasets.value = res.data.items || []
  } finally {
    dsLoading.value = false
  }
}

const openDatasetDialog = () => {
  dsForm.name = ''
  dsForm.rows = ''
  dsVisible.value = true
}

const handleAddDataset = async () => {
  let rows
  try {
    rows = dsForm.rows ? JSON.parse(dsForm.rows) : []
  } catch (e) {
    ElMessage.warning('参数行需为合法 JSON 数组')
    return
  }
  if (!Array.isArray(rows)) {
    ElMessage.warning('参数行需为 JSON 数组')
    return
  }
  dsSaving.value = true
  try {
    await apiCaseApi.addDataset(route.params.id, { name: dsForm.name, rows })
    ElMessage.success('已保存数据集')
    dsVisible.value = false
    loadDatasets()
  } finally {
    dsSaving.value = false
  }
}

const handleDeleteDataset = async (row) => {
  await ElMessageBox.confirm(`确定删除数据集「${row.name || row.id}」？`, '提示', { type: 'warning' })
  await apiCaseApi.delDataset(route.params.id, row.id)
  ElMessage.success('删除成功')
  loadDatasets()
}

const handleSave = async () => {
  if (!form.name) {
    ElMessage.warning('请输入用例名称')
    return
  }
  if (!form.url) {
    ElMessage.warning('请输入请求 URL')
    return
  }
  const tags = tagsInput.value
    ? tagsInput.value.split(',').map((t) => t.trim()).filter(Boolean)
    : []
  const payload = {
    name: form.name,
    system_name: form.system_name,
    module: form.module || null,
    priority: form.priority,
    status: form.status,
    method: form.method,
    url: form.url,
    headers: form.headers,
    params: form.params,
    body_type: form.body_type,
    body: form.body,
    form_data: form.form_data,
    file_field: form.file_field || null,
    assert_rules: form.assert_rules,
    pre_condition: form.pre_condition,
    post_action: form.post_action,
    pre_script: form.pre_script,
    post_script: form.post_script,
    extract_rules: form.extract_rules,
    env_config_id: form.env_config_id || null,
    tags,
  }
  if (isEdit.value) {
    await apiCaseApi.update(route.params.id, payload)
  } else {
    await apiCaseApi.create(payload)
  }
  ElMessage.success('保存成功')
  router.push('/automation/cases')
}

onMounted(() => {
  loadEnvs()
  if (isEdit.value) {
    loadCase(route.params.id)
    loadDatasets()
  }
})
</script>

<style scoped>
.extract-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
</style>
