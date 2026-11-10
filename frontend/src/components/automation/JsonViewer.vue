<template>
  <div class="json-viewer">
    <div class="json-viewer-toolbar" v-if="showToolbar">
      <el-button size="small" :icon="CopyDocument" @click="copy">复制</el-button>
    </div>
    <pre class="json-viewer-body">{{ formatted }}</pre>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument } from '@element-plus/icons-vue'

const props = defineProps({
  value: { type: [String, Object, Array], default: '' },
  showToolbar: { type: Boolean, default: true },
})

const formatted = computed(() => {
  const v = props.value
  if (v === null || v === undefined || v === '') return ''
  if (typeof v === 'string') {
    try {
      return JSON.stringify(JSON.parse(v), null, 2)
    } catch (e) {
      return v
    }
  }
  try {
    return JSON.stringify(v, null, 2)
  } catch (e) {
    return String(v)
  }
})

const copy = async () => {
  try {
    await navigator.clipboard.writeText(formatted.value)
    ElMessage.success('已复制')
  } catch (e) {
    ElMessage.error('复制失败')
  }
}
</script>

<style scoped>
.json-viewer {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  overflow: hidden;
  background: #fafcff;
}
.json-viewer-toolbar {
  display: flex;
  justify-content: flex-end;
  padding: 6px 8px 0;
}
.json-viewer-body {
  margin: 0;
  padding: 12px;
  max-height: 360px;
  overflow: auto;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.6;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
