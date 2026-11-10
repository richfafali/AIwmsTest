<template>
  <div>
    <div style="margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
      <span style="font-weight: 600;">{{ label }}</span>
      <el-button type="primary" size="small" :icon="Plus" @click="addStep">添加步骤</el-button>
    </div>
    <el-table :data="modelValue" border style="width: 100%">
      <el-table-column label="序号" width="70" align="center">
        <template #default="{ $index }">{{ $index + 1 }}</template>
      </el-table-column>
      <el-table-column v-if="showCase" label="关联用例" width="180">
        <template #default="{ row }">
          <el-select v-model="row.case_id" placeholder="可选" clearable filterable size="small">
            <el-option v-for="c in cases" :key="c.id" :label="c.case_no + ' ' + c.title" :value="c.id" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="操作描述" min-width="200">
        <template #default="{ row }">
          <el-input v-model="row.action" type="textarea" :rows="1" placeholder="操作步骤" />
        </template>
      </el-table-column>
      <el-table-column label="预期结果" min-width="180">
        <template #default="{ row }">
          <el-input v-model="row.expected" type="textarea" :rows="1" placeholder="预期结果" />
        </template>
      </el-table-column>
      <el-table-column v-if="showTestData" label="测试数据" min-width="140">
        <template #default="{ row }">
          <el-input v-model="row.test_data" type="textarea" :rows="1" placeholder="测试数据" />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="80" align="center">
        <template #default="{ $index }">
          <el-button type="danger" size="small" :icon="Delete" circle @click="removeStep($index)" />
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
import { Plus, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
  label: { type: String, default: '测试步骤' },
  showCase: { type: Boolean, default: false },
  showTestData: { type: Boolean, default: true },
  cases: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue'])

const addStep = () => {
  const list = [...props.modelValue]
  list.push({ step_no: list.length + 1, action: '', expected: '', test_data: '' })
  emit('update:modelValue', list)
}

const removeStep = (idx) => {
  const list = [...props.modelValue]
  list.splice(idx, 1)
  emit('update:modelValue', list)
}
</script>
