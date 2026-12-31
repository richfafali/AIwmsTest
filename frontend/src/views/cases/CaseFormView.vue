<template>
  <div class="page-container">
    <div class="page-header">
      <h2>{{ isEdit ? '编辑用例' : '新建用例' }}</h2>
      <div>
        <el-button @click="$router.back()">返回</el-button>
        <el-button v-if="can(isEdit ? 'PUT' : 'POST', isEdit ? `/api/test-cases/${route.params.id}` : '/api/test-cases')" type="primary" @click="handleSave">保存</el-button>
      </div>
    </div>

    <el-card class="form-card">
      <el-form :model="form" label-width="100px" style="max-width: 900px;">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="用例标题" required>
              <el-input v-model="form.title" placeholder="请输入用例标题" />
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
            <el-form-item label="WMS模块" required>
              <el-select v-model="form.wms_module" placeholder="选择模块" style="width: 100%">
                <el-option v-for="m in modules" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="子模块">
              <el-input v-model="form.sub_module" placeholder="如：采购入库" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="用例类型">
              <el-select v-model="form.case_type" style="width: 100%">
                <el-option v-for="t in types" :key="t" :label="t" :value="t" />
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
        </el-row>
        <el-form-item label="前置条件">
          <el-input v-model="form.pre_condition" type="textarea" :rows="2" placeholder="前置条件" />
        </el-form-item>
        <el-form-item label="预期结果">
          <el-input v-model="form.expected_result" type="textarea" :rows="2" placeholder="预期结果" />
        </el-form-item>
        <el-row :gutter="20">
          <el-col :span="8">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="创建人">
              <el-input v-model="form.creator" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="测试步骤">
          <StepEditor v-model="form.steps" label="测试步骤" />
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
import { caseApi } from '../../api/case'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)

const modules = ['入库', '出库', '盘点', '调拨', '库存']
const types = ['功能', '接口', '性能']
const priorities = ['P0', 'P1', 'P2', 'P3']
const statuses = ['草稿', '评审中', '已发布', '废弃']

const form = reactive({
  case_no: '',
  title: '',
  wms_module: '入库',
  sub_module: '',
  case_type: '功能',
  priority: 'P2',
  pre_condition: '',
  expected_result: '',
  status: '已发布',
  tags: [],
  creator: '',
  steps: [{ step_no: 1, action: '', expected: '', test_data: '' }],
})

const loadCase = async (id) => {
  const res = await caseApi.get(id)
  const d = res.data
  Object.assign(form, {
    case_no: d.case_no,
    title: d.title,
    wms_module: d.wms_module,
    sub_module: d.sub_module || '',
    case_type: d.case_type,
    priority: d.priority,
    pre_condition: d.pre_condition || '',
    expected_result: d.expected_result || '',
    status: d.status,
    tags: d.tags || [],
    creator: d.creator || '',
    steps: d.steps && d.steps.length ? d.steps : [{ step_no: 1, action: '', expected: '', test_data: '' }],
  })
}

const handleSave = async () => {
  if (!form.title) {
    ElMessage.warning('请输入用例标题')
    return
  }
  const payload = { ...form }
  if (!isEdit.value) delete payload.case_no
  if (isEdit.value) {
    await caseApi.update(route.params.id, payload)
  } else {
    await caseApi.create(payload)
  }
  ElMessage.success('保存成功')
  router.push('/cases')
}

onMounted(() => {
  if (isEdit.value) loadCase(route.params.id)
})
</script>
