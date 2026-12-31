<template>
  <div class="kv-editor">
    <div v-for="(row, idx) in rows" :key="idx" class="kv-row">
      <el-checkbox v-model="row.enabled" @change="emitChange" />
      <el-input v-model="row.key" placeholder="Key" class="kv-key" @input="emitChange" />
      <el-input
        v-model="row.value"
        placeholder="Value（支持 {{变量}} / ${变量}）"
        class="kv-value"
        @input="emitChange"
        @keyup="$emit('value-keyup', $event)"
        @blur="$emit('value-blur')"
      />
      <el-button :icon="Delete" circle size="small" type="danger" plain @click="removeRow(idx)" />
    </div>
    <el-button :icon="Plus" size="small" @click="addRow">添加一行</el-button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Plus, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(['update:modelValue', 'value-keyup', 'value-blur'])

const rows = computed(() => props.modelValue)

const emitChange = () => emit('update:modelValue', rows.value)

const addRow = () => {
  rows.value.push({ key: '', value: '', enabled: true })
  emitChange()
}

const removeRow = (idx) => {
  rows.value.splice(idx, 1)
  emitChange()
}
</script>

<style scoped>
.kv-editor { width: 100%; }
.kv-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.kv-key { flex: 0 0 200px; }
.kv-value { flex: 1; }
</style>
