<template>
  <el-dialog
    :model-value="modelValue"
    width="820px"
    :close-on-click-modal="false"
    append-to-body
    class="code-list-dialog"
    @update:model-value="v => emit('update:modelValue', v)"
    @open="handleOpen"
  >
    <template #header>
      <div class="cl-header">
        <el-icon size="20" :color="iconColor"><Van /></el-icon>
        <span class="cl-title">{{ title }}</span>
      </div>
    </template>

    <div class="cl-tip">
      {{ tip }}
    </div>

    <!-- 拖拽导入（表格上方） -->
    <el-upload
      drag
      :auto-upload="false"
      :show-file-list="false"
      accept=".csv,.txt"
      :on-change="handleFileChange"
      class="cl-upload"
    >
      <el-icon class="el-icon--upload" :size="40"><UploadFilled /></el-icon>
      <div class="el-upload__text">
        将填写好的{{ detailLabel }}模板拖拽到此处，或<em>点击上传</em>
      </div>
      <template #tip>
        <div class="el-upload__tip">支持 CSV / TXT 格式，每行一个单据号，首行表头「{{ detailLabel }}」将自动忽略</div>
      </template>
    </el-upload>

    <!-- 单据号明细表格 -->
    <el-table :data="rows" border size="default" class="cl-table">
      <el-table-column type="index" label="序号" width="70" align="center" />
      <el-table-column :label="detailLabel" min-width="380">
        <template #header>
          <div class="code-col-header">
            <span>{{ detailLabel }}</span>
            <el-button link type="primary" size="small" :icon="Download" @click="downloadTemplate">
              下载导入模板
            </el-button>
          </div>
        </template>
        <template #default="{ row }">
          <el-input v-model="row.code" :placeholder="`请输入${detailLabel}`" />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90" align="center">
        <template #default="{ $index }">
          <el-button link type="primary" :disabled="rows.length === 1" @click="removeRow($index)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="cl-actions">
      <el-button type="primary" plain @click="addRow">+ 添加明细</el-button>
    </div>

    <!-- 扩展区域（如查询结果表格） -->
    <slot name="extra"></slot>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="loading" @click="handleConfirm">{{ confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Van, UploadFilled, Download } from '@element-plus/icons-vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '单据操作' },
  tip: { type: String, default: '' },
  confirmText: { type: String, default: '确定' },
  loading: { type: Boolean, default: false },
  iconColor: { type: String, default: '#409eff' },
  detailLabel: { type: String, default: '单据号' },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const rows = ref([{ code: '' }])

const handleOpen = () => {
  rows.value = [{ code: '' }]
}

const addRow = () => {
  rows.value.push({ code: '' })
}

const removeRow = (index) => {
  if (rows.value.length === 1) return
  rows.value.splice(index, 1)
}

// 汇总表格中所有非空单据号，去重并保持顺序
const collectCodes = () => {
  const codes = []
  const seen = new Set()
  rows.value.forEach(r => {
    const code = String(r.code || '').trim()
    if (code && !seen.has(code)) {
      seen.add(code)
      codes.push(code)
    }
  })
  return codes
}

const handleConfirm = () => {
  const codes = collectCodes()
  if (codes.length === 0) {
    ElMessage.warning(`请在表格中至少填写一个${props.detailLabel}`)
    return
  }
  emit('confirm', codes)
}

// ===== 模板下载（CSV，UTF-8 BOM，Excel 可直接打开） =====
const downloadTemplate = () => {
  const header = props.detailLabel
  const content = `﻿${header}\nDGFASCRKTZ20260929334-ZD\n`
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${header}导入模板.csv`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

// ===== 文件解析：每行第一个单元格作为单据号 =====
const parseCodeFile = (text) => {
  // 去 BOM
  const clean = text.replace(/^﻿/, '')
  const lines = clean.split(/\r?\n/)
  const codes = []
  lines.forEach((line, idx) => {
    const raw = line.split(',')[0] || ''
    let cell = raw.trim().replace(/^["']|["']$/g, '').trim()
    if (!cell) return
    // 首行表头忽略
    if (idx === 0 && cell === props.detailLabel) return
    if (!codes.includes(cell)) codes.push(cell)
  })
  return codes
}

const handleFileChange = (uploadFile) => {
  const file = uploadFile.raw
  if (!file) return
  const reader = new FileReader()
  reader.onload = (e) => {
    try {
      const codes = parseCodeFile(String(e.target.result || ''))
      if (codes.length === 0) {
        ElMessage.warning('文件中未解析到有效单据号，请按模板填写')
        return
      }
      rows.value = codes.map(code => ({ code }))
      ElMessage.success(`导入成功，共 ${codes.length} 个单据号`)
    } catch (err) {
      ElMessage.error('文件解析失败，请使用最新模板')
    }
  }
  reader.readAsText(file, 'utf-8')
}

// 暴露给父组件获取当前单据号（可选）
defineExpose({ collectCodes })
</script>

<style scoped>
.cl-header {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cl-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.cl-tip {
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-secondary);
  background: #f4f8ff;
  border-left: 3px solid #409eff;
  border-radius: 4px;
  padding: 10px 14px;
  margin-bottom: 16px;
}

.code-col-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-right: 8px;
}

.cl-actions {
  margin-top: 14px;
}

.cl-table :deep(.el-input__wrapper) {
  padding: 2px 10px;
}

.cl-upload {
  width: 100%;
  margin-bottom: 14px;
}

.cl-upload :deep(.el-upload-dragger) {
  width: 100%;
  padding: 14px;
}

.cl-upload :deep(.el-icon--upload) {
  color: #a0cfff;
  margin-bottom: 4px;
}

.cl-upload :deep(.el-upload__text) {
  font-size: 13px;
  color: var(--text-regular);
}

.cl-upload :deep(.el-upload__tip) {
  margin-top: 6px;
}
</style>
