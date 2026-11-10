<template>
  <div class="assert-editor">
    <div v-for="(row, idx) in rows" :key="idx" class="assert-row">
      <el-select v-model="row.type" style="width: 120px" @change="onTypeChange(row)">
        <el-option v-for="t in types" :key="t.value" :label="t.label" :value="t.value" />
      </el-select>
      <el-input
        v-model="row.target"
        placeholder="字段路径，如 rt_code / data.orderNo"
        style="width: 240px"
        :disabled="row.type !== 'json'"
      />
      <el-select v-model="row.operator" style="width: 120px">
        <el-option v-for="op in operatorsOf(row.type)" :key="op.value" :label="op.label" :value="op.value" />
      </el-select>
      <el-input
        v-model="row.expected"
        placeholder="期望值"
        style="width: 200px"
        :disabled="row.type === 'script' || row.operator === 'exists' || row.operator === 'not_exists'"
      />
      <el-button :icon="Delete" circle size="small" type="danger" plain @click="removeRow(idx)" />
    </div>
    <el-button :icon="Plus" size="small" @click="addRow">添加断言</el-button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Plus, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue'])

const rows = computed(() => props.modelValue)

const types = [
  { value: 'status', label: '状态码' },
  { value: 'json', label: 'JSON字段' },
  { value: 'text', label: '响应文本' },
  { value: 'time', label: '响应耗时' },
  { value: 'script', label: '自定义脚本' },
]

const OP_MAP = {
  status: [
    { value: '=', label: '等于' },
    { value: '!=', label: '不等于' },
    { value: '>=', label: '大于等于' },
    { value: '<=', label: '小于等于' },
  ],
  json: [
    { value: '=', label: '等于' },
    { value: '!=', label: '不等于' },
    { value: 'exists', label: '存在' },
    { value: 'not_exists', label: '不存在' },
    { value: 'contains', label: '包含' },
    { value: 'regex', label: '正则匹配' },
  ],
  text: [
    { value: 'contains', label: '包含' },
    { value: 'not_contains', label: '不包含' },
    { value: 'regex', label: '正则匹配' },
  ],
  time: [
    { value: '<=', label: '小于等于(ms)' },
    { value: '<', label: '小于(ms)' },
  ],
  script: [{ value: '=', label: '-' }],
}

const operatorsOf = (type) => OP_MAP[type] || OP_MAP.json

const emitChange = () => emit('update:modelValue', rows.value)

const onTypeChange = (row) => {
  const ops = operatorsOf(row.type)
  if (!ops.find((o) => o.value === row.operator)) {
    row.operator = ops[0].value
  }
  emitChange()
}

const addRow = () => {
  rows.value.push({ type: 'status', target: '', operator: '=', expected: 200 })
  emitChange()
}

const removeRow = (idx) => {
  rows.value.splice(idx, 1)
  emitChange()
}
</script>

<style scoped>
.assert-editor { width: 100%; }
.assert-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}
</style>
