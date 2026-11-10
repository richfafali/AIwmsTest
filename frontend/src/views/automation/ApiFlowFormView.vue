<template>
  <div class="page-container">
    <div class="page-header">
      <h2>{{ isEdit ? '编辑接口场景' : '新建接口场景' }}</h2>
      <div>
        <el-button @click="$router.back()">返回</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
        <el-button type="success" :icon="VideoPlay" :disabled="!isEdit" @click="handleRun">执行</el-button>
      </div>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="场景名称" required>
              <el-input v-model="form.name" placeholder="请输入场景名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="场景编号" v-if="isEdit">
              <el-input v-model="form.flow_no" disabled />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="所属系统" required>
              <el-select v-model="form.system_name" style="width: 100%" @change="handleSystemChange">
                <el-option v-for="s in systemOptions" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="模块" required>
              <el-select v-model="form.module" placeholder="选择模块" style="width: 100%">
                <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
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
          <el-col :span="6">
            <el-form-item label="失败策略">
              <el-select v-model="form.fail_strategy" style="width: 100%">
                <el-option label="失败停止" value="stop" />
                <el-option label="失败继续" value="continue" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="执行环境">
              <el-select v-model="form.env_config_id" clearable filterable placeholder="选择环境" style="width: 100%">
                <el-option v-for="e in envOptions" :key="e.id" :label="e.name" :value="e.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="关联业务场景">
              <el-select v-model="form.scenario_id" clearable filterable placeholder="选择业务场景库场景" style="width: 100%">
                <el-option v-for="s in scenarioOptions" :key="s.id" :label="s.scenario_no + ' ' + s.name" :value="s.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="场景描述">
          <el-input v-model="form.description" type="textarea" :rows="2" placeholder="场景描述" />
        </el-form-item>
      </el-form>
    </el-card>

    <div class="steps-header">
      <h3>步骤编排</h3>
      <el-button type="primary" size="small" :icon="Plus" @click="addStep">添加步骤</el-button>
    </div>

    <el-empty v-if="!form.steps.length" description="暂无步骤，请点击「添加步骤」" />

    <el-card v-for="(step, idx) in form.steps" :key="idx" class="step-card">
      <template #header>
        <div class="step-card-header">
          <span class="step-title">步骤 {{ idx + 1 }}</span>
          <div>
            <el-button size="small" :icon="Top" :disabled="idx === 0" @click="moveStep(idx, -1)" />
            <el-button size="small" :icon="Bottom" :disabled="idx === form.steps.length - 1" @click="moveStep(idx, 1)" />
            <el-button size="small" type="danger" :icon="Delete" @click="removeStep(idx)" />
          </div>
        </div>
      </template>

      <el-form :model="step" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="步骤名称">
              <el-input v-model="step.name" placeholder="步骤名称（可选，默认取用例名）" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="接口用例">
              <el-select v-model="step.api_case_id" clearable filterable placeholder="选择接口用例" style="width: 100%">
                <el-option v-for="c in caseOptions" :key="c.id" :label="c.case_no + ' ' + c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="启用">
              <el-switch v-model="step.enabled" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="循环次数">
              <el-input-number v-model="step.loop_count" :min="1" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="重试次数">
              <el-input-number v-model="step.retry_count" :min="0" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="重试间隔(秒)">
              <el-input-number v-model="step.retry_interval" :min="0" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="失败策略">
              <el-select v-model="step.on_fail" style="width: 100%">
                <el-option label="失败停止" value="stop" />
                <el-option label="失败继续" value="continue" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="跳过失败">
              <el-switch v-model="step.skip_on_fail" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="强制通过">
              <el-switch v-model="step.force_pass" :active-value="1" :inactive-value="0" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="执行条件">
          <el-input v-model="step.condition" placeholder="如 ${flag}=='Y'，留空则始终执行" />
        </el-form-item>
        <el-form-item label="提取变量">
          <div class="extract-editor">
            <div class="extract-tip">上一步响应字段提取给后续步骤，如 name=orderNo path=data.orderNo</div>
            <div v-for="(rule, rIdx) in step.extract_rules" :key="rIdx" class="extract-row">
              <el-input v-model="rule.name" placeholder="变量名，如 orderNo" style="width: 200px" />
              <el-input v-model="rule.path" placeholder="响应路径，如 data.orderNo" style="width: 260px" />
              <el-button :icon="Delete" circle size="small" type="danger" plain @click="removeExtract(step, rIdx)" />
            </div>
            <el-button :icon="Plus" size="small" @click="addExtract(step)">添加提取</el-button>
          </div>
        </el-form-item>
        <el-collapse>
          <el-collapse-item title="断言覆盖（留空则用用例自带断言）">
            <AssertionEditor v-model="step.assert_override" />
          </el-collapse-item>
        </el-collapse>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Plus, Delete, Top, Bottom, VideoPlay } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { apiFlowApi } from '../../api/apiFlow'
import { apiCaseApi } from '../../api/apiCase'
import { scenarioApi } from '../../api/scenario'
import { envConfigApi } from '../../api/envConfig'
import { SCENARIO_SYSTEM_LABELS, modulesOfSystem } from '../../constants/scenario'
import AssertionEditor from '../../components/automation/AssertionEditor.vue'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)

const systemOptions = SCENARIO_SYSTEM_LABELS
const statuses = ['草稿', '已生效', '废弃']

const envOptions = ref([])
const scenarioOptions = ref([])
const caseOptions = ref([])

const defaultStep = () => ({
  step_no: 1,
  api_case_id: null,
  name: '',
  enabled: 1,
  condition: '',
  loop_count: 1,
  skip_on_fail: 0,
  force_pass: 0,
  extract_rules: [],
  assert_override: [],
  retry_count: 0,
  retry_interval: 0,
  on_fail: 'stop',
})

const form = reactive({
  flow_no: '',
  name: '',
  system_name: 'OMS',
  module: modulesOfSystem('OMS')[0] || '',
  description: '',
  env_config_id: null,
  scenario_id: null,
  status: '已生效',
  fail_strategy: 'stop',
  steps: [defaultStep()],
})

const moduleOptions = computed(() => modulesOfSystem(form.system_name))

const handleSystemChange = () => {
  form.module = modulesOfSystem(form.system_name)[0] || ''
}

const addStep = () => {
  form.steps.push(defaultStep())
}

const removeStep = (idx) => {
  form.steps.splice(idx, 1)
}

const moveStep = (idx, offset) => {
  const target = idx + offset
  if (target < 0 || target >= form.steps.length) return
  const list = form.steps
  const tmp = list[idx]
  list[idx] = list[target]
  list[target] = tmp
}

const addExtract = (step) => {
  step.extract_rules.push({ name: '', path: '' })
}

const removeExtract = (step, idx) => {
  step.extract_rules.splice(idx, 1)
}

const loadEnvs = async () => {
  const res = await envConfigApi.list({ size: 500 })
  envOptions.value = res.data.items
}

const loadScenarios = async () => {
  const res = await scenarioApi.list({ size: 500 })
  scenarioOptions.value = res.data.items
}

const loadCases = async () => {
  const res = await apiCaseApi.list({ page: 1, size: 500 })
  caseOptions.value = res.data.items
}

const loadFlow = async (id) => {
  const res = await apiFlowApi.get(id)
  const { flow, steps } = res.data
  Object.assign(form, {
    flow_no: flow.flow_no,
    name: flow.name,
    system_name: flow.system_name || 'OMS',
    module: flow.module || '',
    description: flow.description || '',
    env_config_id: flow.env_config_id ?? null,
    scenario_id: flow.scenario_id ?? null,
    status: flow.status || '已生效',
    fail_strategy: flow.fail_strategy || 'stop',
    steps: (steps || []).map((s) => ({
      step_no: s.step_no,
      api_case_id: s.api_case_id ?? null,
      name: s.name || '',
      enabled: s.enabled ?? 1,
      condition: s.condition || '',
      loop_count: s.loop_count ?? 1,
      skip_on_fail: s.skip_on_fail ?? 0,
      force_pass: s.force_pass ?? 0,
      extract_rules: Array.isArray(s.extract_rules) ? s.extract_rules : [],
      assert_override: Array.isArray(s.assert_override) ? s.assert_override : [],
      retry_count: s.retry_count ?? 0,
      retry_interval: s.retry_interval ?? 0,
      on_fail: s.on_fail || 'stop',
    })),
  })
}

const buildPayload = () => ({
  name: form.name,
  system_name: form.system_name,
  module: form.module,
  description: form.description,
  env_config_id: form.env_config_id || null,
  scenario_id: form.scenario_id || null,
  status: form.status,
  fail_strategy: form.fail_strategy,
  steps: form.steps.map((s, i) => ({
    step_no: i + 1,
    api_case_id: s.api_case_id || null,
    name: s.name || null,
    enabled: s.enabled,
    condition: s.condition || null,
    loop_count: s.loop_count || 1,
    skip_on_fail: s.skip_on_fail,
    force_pass: s.force_pass,
    extract_rules: s.extract_rules || [],
    assert_override: s.assert_override || [],
    retry_count: s.retry_count || 0,
    retry_interval: s.retry_interval || 0,
    on_fail: s.on_fail,
  })),
})

const handleSave = async () => {
  if (!form.name) {
    ElMessage.warning('请输入场景名称')
    return
  }
  if (!form.system_name || !form.module) {
    ElMessage.warning('请选择所属系统与模块')
    return
  }
  const payload = buildPayload()
  if (isEdit.value) {
    await apiFlowApi.update(route.params.id, payload)
  } else {
    await apiFlowApi.create(payload)
  }
  ElMessage.success('保存成功')
  router.push('/automation/flows')
}

const handleRun = async () => {
  if (!isEdit.value) {
    ElMessage.warning('请先保存场景后再执行')
    return
  }
  const res = await apiFlowApi.run(route.params.id)
  ElMessage.success('已开始执行')
  router.push(`/automation/runs/${res.data.run_id}`)
}

onMounted(async () => {
  await Promise.all([loadEnvs(), loadScenarios(), loadCases()])
  if (isEdit.value) loadFlow(route.params.id)
})
</script>

<style scoped>
.steps-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin: 24px 0 12px;
  max-width: 960px;
}

.steps-header h3 {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary, #303133);
  padding-left: 10px;
  border-left: 3px solid var(--primary-color, #409eff);
}

.step-card {
  max-width: 960px;
  margin-bottom: 16px;
}

.step-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.step-title {
  font-weight: 600;
  color: var(--text-primary, #303133);
}

.extract-editor {
  width: 100%;
}

.extract-tip {
  font-size: 12px;
  color: var(--text-secondary, #909399);
  margin-bottom: 8px;
}

.extract-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
</style>
