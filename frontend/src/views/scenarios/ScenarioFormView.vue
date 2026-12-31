<template>
  <div class="page-container">
    <div class="page-header">
      <h2>{{ isEdit ? '编辑场景' : '新建场景' }}</h2>
      <div>
        <el-button @click="$router.back()">返回</el-button>
        <el-button v-if="can(isEdit ? 'PUT' : 'POST', isEdit ? `/api/scenarios/${route.params.id}` : '/api/scenarios')" type="primary" @click="handleSave">保存</el-button>
      </div>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-width="100px" style="max-width: 900px;">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="场景名称" required>
              <el-input v-model="form.name" placeholder="请输入场景名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="场景编号" v-if="isEdit">
              <el-input v-model="form.scenario_no" disabled />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="所属系统" required>
              <el-select v-model="form.system" style="width: 100%" @change="handleSystemChange">
                <el-option v-for="s in systemOptions" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="模块" required>
              <el-select v-model="form.wms_module" style="width: 100%">
                <el-option v-for="m in moduleOptions" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="场景类型">
              <el-select v-model="form.scenario_type" style="width: 100%">
                <el-option v-for="t in types" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="难度">
              <el-select v-model="form.difficulty" style="width: 100%">
                <el-option v-for="d in difficulties" :key="d" :label="d" :value="d" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="20">
          <el-col :span="6">
            <el-form-item label="预计(分钟)">
              <el-input-number v-model="form.estimated_duration" :min="0" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="场景描述">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="创建人">
          <el-input v-model="form.creator" style="width: 200px" />
        </el-form-item>
        <el-form-item label="场景步骤">
          <StepEditor v-model="form.steps" label="场景步骤" :show-case="true" :show-test-data="false" :cases="caseOptions" />
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import StepEditor from '../../components/common/StepEditor.vue'
import { scenarioApi } from '../../api/scenario'
import { caseApi } from '../../api/case'
import { SCENARIO_SYSTEM_LABELS, modulesOfSystem } from '../../constants/scenario'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)

const systemOptions = SCENARIO_SYSTEM_LABELS
const types = ['正向', '异常', '边界']
const difficulties = ['简单', '中等', '复杂']

const caseOptions = ref([])

const form = reactive({
  scenario_no: '',
  name: '',
  system: 'WMS',
  wms_module: '入库',
  description: '',
  scenario_type: '正向',
  difficulty: '中等',
  estimated_duration: 30,
  creator: '',
  steps: [{ step_no: 1, case_id: null, action: '', expected: '' }],
})

const moduleOptions = computed(() => modulesOfSystem(form.system))

const handleSystemChange = () => {
  form.wms_module = modulesOfSystem(form.system)[0] || ''
}

const loadCases = async () => {
  const res = await caseApi.list({ page: 1, size: 500 })
  caseOptions.value = res.data.items
}

const loadScenario = async (id) => {
  const res = await scenarioApi.get(id)
  const d = res.data
  Object.assign(form, {
    scenario_no: d.scenario_no,
    name: d.name,
    system: d.system || 'WMS',
    wms_module: d.wms_module,
    description: d.description || '',
    scenario_type: d.scenario_type,
    difficulty: d.difficulty,
    estimated_duration: d.estimated_duration,
    creator: d.creator || '',
    steps: d.steps && d.steps.length ? d.steps : [{ step_no: 1, case_id: null, action: '', expected: '' }],
  })
}

const handleSave = async () => {
  if (!form.name) {
    ElMessage.warning('请输入场景名称')
    return
  }
  if (!form.system || !form.wms_module) {
    ElMessage.warning('请选择所属系统与模块')
    return
  }
  const payload = { ...form }
  if (!isEdit.value) delete payload.scenario_no
  if (isEdit.value) {
    await scenarioApi.update(route.params.id, payload)
  } else {
    await scenarioApi.create(payload)
  }
  ElMessage.success('保存成功')
  router.push('/scenarios')
}

onMounted(async () => {
  await loadCases()
  if (isEdit.value) loadScenario(route.params.id)
})
</script>
