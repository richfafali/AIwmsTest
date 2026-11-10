<template>
  <el-dialog
    :model-value="modelValue"
    width="860px"
    :close-on-click-modal="false"
    append-to-body
    class="code-list-dialog"
    @update:model-value="v => emit('update:modelValue', v)"
    @open="handleOpen"
  >
    <template #header>
      <div class="cl-header">
        <el-icon size="20" :color="iconColor"><Search /></el-icon>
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
      accept=".xls,.csv,.txt"
      :on-change="handleFileChange"
      class="cl-upload"
    >
      <el-icon class="el-icon--upload" :size="40"><UploadFilled /></el-icon>
      <div class="el-upload__text">
        将填写好的 Excel 模板拖拽到此处，或<em>点击上传</em>
      </div>
      <template #tip>
        <div class="el-upload__tip">支持 Excel(.xls) / CSV 格式，首行表头将自动忽略</div>
      </template>
    </el-upload>

    <!-- 查询条件表格 -->
    <el-table :data="rows" border size="default" class="cl-table">
      <el-table-column type="index" label="序号" width="60" align="center" />
      <el-table-column label="物料编码" min-width="180">
        <template #header>
          <div class="code-col-header">
            <span>物料编码</span>
            <el-button link type="primary" size="small" :icon="Download" @click="downloadTemplate">
              下载导入模板
            </el-button>
          </div>
        </template>
        <template #default="{ row }">
          <el-input v-model="row.material" placeholder="物料编码" />
        </template>
      </el-table-column>
      <el-table-column label="订单类型" width="130">
        <template #default="{ row }">
          <el-input v-model="row.docTyp" placeholder="订单类型" />
        </template>
      </el-table-column>
      <el-table-column label="公司编码" width="130">
        <template #default="{ row }">
          <el-input v-model="row.plant" placeholder="公司编码" />
        </template>
      </el-table-column>
      <el-table-column label="操作" width="70" align="center">
        <template #default="{ $index }">
          <el-button link type="primary" :disabled="rows.length === 1" @click="removeRow($index)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="cl-actions">
      <el-button type="primary" plain @click="addRow">+ 添加明细</el-button>
    </div>

    <!-- 查询结果 -->
    <div v-if="results.length" class="result-wrap">
      <div class="result-title">
        <el-icon color="#67c23a"><DataLine /></el-icon>
        <span>查询结果（共 {{ results.length }} 条）</span>
      </div>
      <el-table :data="results" border size="small" class="result-table">
        <el-table-column label="公司编码" prop="plant" width="90" align="center" />
        <el-table-column label="订单类型" prop="docTyp" width="80" align="center" />
        <el-table-column label="物料编码" prop="material" min-width="130" />
        <el-table-column label="可用量" prop="avaQty" width="110" align="right" />
        <el-table-column label="良品库存量" prop="zlpsl" width="110" align="right" />
        <el-table-column label="逻辑仓编码" prop="lgort" width="100" align="center" />
      </el-table>
    </div>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="loading" @click="handleConfirm">{{ confirmText }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Search, UploadFilled, Download, DataLine } from '@element-plus/icons-vue'

defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: '查询SAP可用量' },
  tip: { type: String, default: '' },
  confirmText: { type: String, default: '查 询' },
  loading: { type: Boolean, default: false },
  iconColor: { type: String, default: '#e6a23c' },
  results: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'confirm'])

const defaultRow = () => ({ material: '', docTyp: '6', plant: '1011' })
const rows = ref([defaultRow()])

const handleOpen = () => {
  rows.value = [defaultRow()]
}

const addRow = () => {
  rows.value.push(defaultRow())
}

const removeRow = (index) => {
  if (rows.value.length === 1) return
  rows.value.splice(index, 1)
}

const handleConfirm = () => {
  const valid = []
  for (let i = 0; i < rows.value.length; i++) {
    const r = rows.value[i]
    if (!r.material) {
      ElMessage.warning(`第 ${i + 1} 行物料编码不能为空`)
      return
    }
    if (!r.docTyp) {
      ElMessage.warning(`第 ${i + 1} 行订单类型不能为空`)
      return
    }
    if (!r.plant) {
      ElMessage.warning(`第 ${i + 1} 行公司编码不能为空`)
      return
    }
    valid.push({
      material: String(r.material).trim(),
      docTyp: String(r.docTyp).trim(),
      plant: String(r.plant).trim(),
    })
  }
  emit('confirm', valid)
}

// ===== Excel 模板下载（HTML 表格 .xls） =====
const downloadTemplate = () => {
  const html = [
    '<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:x="urn:schemas-microsoft-com:office:excel" xmlns="http://www.w3.org/TR/REC-html40">',
    '<head><meta charset="UTF-8"></head><body>',
    '<table border="1">',
    '<tr><td>物料编码</td><td>订单类型</td><td>公司编码</td></tr>',
    '<tr><td>104356539</td><td>6</td><td>1011</td></tr>',
    '</table>',
    '</body></html>',
  ].join('')
  const blob = new Blob(['\uFEFF' + html], { type: 'application/vnd.ms-excel;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'SAP可用量查询模板.xls'
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

// ===== 文件解析：支持 .xls(HTML表格) 和 .csv =====
const parseFile = (text) => {
  const items = []
  const mapRow = (cells) => ({
    material: cells[0],
    docTyp: cells[1] || '6',
    plant: cells[2] || '1011',
  })
  if (text.includes('<table') || text.includes('<Table')) {
    const trRegex = /<tr[^>]*>([\s\S]*?)<\/tr>/gi
    const tdRegex = /<td[^>]*>([\s\S]*?)<\/td>/gi
    let trMatch
    let isFirstRow = true
    while ((trMatch = trRegex.exec(text)) !== null) {
      const cells = []
      let tdMatch
      const trContent = trMatch[1]
      while ((tdMatch = tdRegex.exec(trContent)) !== null) {
        cells.push(tdMatch[1].replace(/<[^>]+>/g, '').trim())
      }
      if (cells.length < 3) continue
      if (isFirstRow && (cells[0] === '物料编码' || cells[0].includes('物料'))) {
        isFirstRow = false
        continue
      }
      isFirstRow = false
      items.push(mapRow(cells))
    }
  } else {
    const clean = text.replace(/^\uFEFF/, '')
    const lines = clean.split(/\r?\n/)
    lines.forEach((line, idx) => {
      const cells = line.split(',').map(c => c.trim().replace(/^["']|["']$/g, '').trim())
      if (cells.length < 3 || !cells[0]) return
      if (idx === 0 && cells[0] === '物料编码') return
      items.push(mapRow(cells))
    })
  }
  return items
}

const handleFileChange = (uploadFile) => {
  const file = uploadFile.raw
  if (!file) return
  const reader = new FileReader()
  reader.onload = (e) => {
    try {
      const items = parseFile(String(e.target.result || ''))
      if (items.length === 0) {
        ElMessage.warning('文件中未解析到有效数据，请按模板填写')
        return
      }
      rows.value = items
      ElMessage.success(`导入成功，共 ${items.length} 条明细`)
    } catch (err) {
      ElMessage.error('文件解析失败，请使用最新模板')
    }
  }
  reader.readAsText(file, 'utf-8')
}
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
  border-left: 3px solid #e6a23c;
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

.result-wrap {
  margin-top: 18px;
  border-top: 1px dashed #dcdfe6;
  padding-top: 14px;
}

.result-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 10px;
}
</style>
