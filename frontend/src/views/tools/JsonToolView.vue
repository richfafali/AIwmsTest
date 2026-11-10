<template>
  <div class="page-container json-tool-page">
    <div class="page-header">
      <h2>JSON 工具</h2>
      <div class="page-header-right">
        <el-radio-group v-model="mode">
          <el-radio-button value="single">格式化</el-radio-button>
          <el-radio-button value="compare">对比</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <!-- ============ 格式化模式 ============ -->
    <template v-if="mode === 'single'">
      <div class="toolbar-card">
        <el-button type="primary" :icon="MagicStick" @click="doFormat">格式化</el-button>
        <el-select v-model="indent" style="width: 96px">
          <el-option :value="2" label="2 空格" />
          <el-option :value="4" label="4 空格" />
          <el-option value="tab" label="Tab" />
        </el-select>
        <el-button :icon="Minus" @click="doCompress">压缩</el-button>
        <el-button :icon="CircleCheck" @click="doValidate">校验</el-button>
        <el-button :icon="Right" @click="doEscape">转义</el-button>
        <el-button :icon="Back" @click="doUnescape">去除转义</el-button>
        <el-divider direction="vertical" />
        <el-button :icon="DocumentCopy" @click="doCopy">复制</el-button>
        <el-button :icon="Download" @click="doDownload">下载</el-button>
        <el-button :icon="Files" @click="doSample">示例</el-button>
        <el-button :icon="Delete" @click="doClear">清空</el-button>
        <span class="toolbar-hint">快捷键：Ctrl+F 查找</span>
      </div>

      <div class="editor-card">
        <JsonEditor
          ref="editorRef"
          v-model="code"
          placeholder="在此输入或粘贴 JSON 内容..."
          @cursor="onCursor"
        />
      </div>

      <div class="status-bar">
        <span class="st" :class="{ ok: jsonState.valid === true, err: jsonState.valid === false }">
          <el-icon v-if="jsonState.valid === true"><CircleCheckFilled /></el-icon>
          <el-icon v-else-if="jsonState.valid === false"><CircleCloseFilled /></el-icon>
          {{ jsonState.message }}
        </span>
        <span class="sp">行 {{ cursor.line }}，列 {{ cursor.col }}</span>
        <span class="sp">{{ code.length }} 字符</span>
        <span class="sp">{{ lineTotal }} 行</span>
      </div>
    </template>

    <!-- ============ 对比模式 ============ -->
    <template v-else>
      <div class="toolbar-card">
        <el-button type="primary" :icon="Switch" @click="runCompare">开始对比</el-button>
        <el-button :icon="RefreshLeft" @click="swapSides">交换左右</el-button>
        <el-checkbox v-model="onlyDiff" :disabled="!diffRows.length" style="margin-left: 8px">仅显示差异</el-checkbox>
        <el-button :icon="DocumentCopy" :disabled="!diffRows.length" @click="copyDiff">复制差异</el-button>
        <el-button :icon="Delete" :disabled="!diffRows.length" @click="clearDiff">清除结果</el-button>
        <span class="toolbar-hint">对比前会自动格式化两侧 JSON</span>
      </div>

      <div class="compare-grid">
        <div class="compare-pane">
          <div class="pane-title">原始 JSON</div>
          <div class="pane-editor">
            <JsonEditor ref="leftRef" v-model="leftCode" placeholder="粘贴原始 JSON..." />
          </div>
        </div>
        <div class="compare-pane">
          <div class="pane-title">目标 JSON</div>
          <div class="pane-editor">
            <JsonEditor ref="rightRef" v-model="rightCode" placeholder="粘贴目标 JSON..." />
          </div>
        </div>
      </div>

      <div v-if="diffRows.length" class="diff-card">
        <div class="diff-header">
          <span class="diff-title">差异结果</span>
          <span class="diff-summary">
            <template v-if="diffStat.add === 0 && diffStat.del === 0">
              <el-tag type="success" size="small" effect="light">两侧内容完全一致</el-tag>
            </template>
            <template v-else>
              <el-tag type="danger" size="small" effect="light">- {{ diffStat.del }} 行</el-tag>
              <el-tag type="success" size="small" effect="light">+ {{ diffStat.add }} 行</el-tag>
            </template>
          </span>
        </div>
        <div class="diff-body">
          <div v-for="(row, i) in visibleDiffRows" :key="i" class="diff-row" :class="row.type">
            <span class="diff-sign">{{ row.type === 'add' ? '+' : row.type === 'del' ? '-' : '' }}</span>
            <span class="diff-text">{{ row.text }}</span>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import {
  MagicStick, Minus, CircleCheck, Right, Back, DocumentCopy, Download, Delete, Files,
  Switch, RefreshLeft, CircleCheckFilled, CircleCloseFilled,
} from '@element-plus/icons-vue'
import JsonEditor from '../../components/common/JsonEditor.vue'

const mode = ref('single')

/* ================= 格式化模式 ================= */
const code = ref('')
const indent = ref(2)
const editorRef = ref(null)
const cursor = ref({ line: 1, col: 1 })

const lineTotal = computed(() => (code.value ? code.value.split('\n').length : 0))

const onCursor = (c) => { cursor.value = c }

const friendlyError = (msg) => {
  const m = /position\s+(\d+)/i.exec(msg)
  if (m) {
    const pos = Math.min(+m[1], code.value.length)
    const before = code.value.slice(0, pos)
    const line = before.split('\n').length
    const col = pos - before.lastIndexOf('\n')
    return `第 ${line} 行第 ${col} 列附近出错：${msg}`
  }
  const m2 = /line\s+(\d+)\s+column\s+(\d+)/i.exec(msg)
  if (m2) return `第 ${m2[1]} 行第 ${m2[2]} 列附近出错：${msg}`
  return msg
}

const jsonState = computed(() => {
  const t = code.value.trim()
  if (!t) return { valid: null, message: '等待输入 JSON' }
  try {
    JSON.parse(t)
    return { valid: true, message: 'JSON 格式有效' }
  } catch (e) {
    return { valid: false, message: friendlyError(e.message) }
  }
})

const doFormat = () => {
  if (!code.value.trim()) return ElMessage.warning('请先输入 JSON 内容')
  try {
    const ind = indent.value === 'tab' ? '\t' : indent.value
    code.value = JSON.stringify(JSON.parse(code.value), null, ind)
    ElMessage.success('格式化完成')
  } catch (e) {
    ElMessage.error('JSON 无效：' + friendlyError(e.message))
  }
}

const doCompress = () => {
  if (!code.value.trim()) return ElMessage.warning('请先输入 JSON 内容')
  try {
    code.value = JSON.stringify(JSON.parse(code.value))
    ElMessage.success('压缩完成')
  } catch (e) {
    ElMessage.error('JSON 无效：' + friendlyError(e.message))
  }
}

const doValidate = () => {
  if (!code.value.trim()) return ElMessage.warning('请先输入 JSON 内容')
  try {
    JSON.parse(code.value)
    ElMessage.success('JSON 格式有效')
  } catch (e) {
    ElMessage.error('JSON 无效：' + friendlyError(e.message))
  }
}

const doEscape = () => {
  if (!code.value) return ElMessage.warning('请先输入内容')
  code.value = JSON.stringify(code.value)
  ElMessage.success('转义完成')
}

const doUnescape = () => {
  if (!code.value.trim()) return ElMessage.warning('请先输入内容')
  try {
    const v = JSON.parse(code.value)
    if (typeof v !== 'string') return ElMessage.warning('当前内容不是 JSON 字符串，无法去除转义')
    code.value = v
    ElMessage.success('去除转义完成')
  } catch (e) {
    ElMessage.error('解析失败：' + friendlyError(e.message))
  }
}

const doCopy = async () => {
  if (!code.value) return ElMessage.warning('没有可复制的内容')
  try {
    await navigator.clipboard.writeText(code.value)
    ElMessage.success('已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}

const doDownload = () => {
  if (!code.value) return ElMessage.warning('没有可下载的内容')
  const blob = new Blob([code.value], { type: 'application/json;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `json-${Date.now()}.json`
  a.click()
  URL.revokeObjectURL(a.href)
}

const doClear = () => {
  code.value = ''
}

const doSample = () => {
  const sample = {
    name: 'WMS 智测平台',
    version: '1.0.0',
    modules: ['用例管理', '业务场景库', '接口自动化', '在线工具'],
    env: { STG: 'https://stg.example.com', UAT: 'https://uat.example.com' },
    enabled: true,
    retry: 3,
    remark: null,
  }
  code.value = JSON.stringify(sample, null, indent.value === 'tab' ? '\t' : indent.value)
}

/* ================= 对比模式 ================= */
const leftCode = ref('')
const rightCode = ref('')
const leftRef = ref(null)
const rightRef = ref(null)
const diffRows = ref([])
const onlyDiff = ref(false)

const diffLines = (a, b) => {
  const al = a.split('\n')
  const bl = b.split('\n')
  const n = al.length
  const m = bl.length
  const dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1))
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i][j] = al[i] === bl[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }
  const rows = []
  let i = 0
  let j = 0
  while (i < n && j < m) {
    if (al[i] === bl[j]) { rows.push({ type: 'same', text: al[i] }); i++; j++ }
    else if (dp[i + 1][j] >= dp[i][j + 1]) { rows.push({ type: 'del', text: al[i] }); i++ }
    else { rows.push({ type: 'add', text: bl[j] }); j++ }
  }
  while (i < n) rows.push({ type: 'del', text: al[i++] })
  while (j < m) rows.push({ type: 'add', text: bl[j++] })
  return rows
}

const runCompare = () => {
  let l = leftCode.value.trim()
  let r = rightCode.value.trim()
  if (!l || !r) return ElMessage.warning('请先在两侧输入 JSON 内容')
  try {
    l = JSON.stringify(JSON.parse(l), null, 2)
  } catch {
    return ElMessage.error('左侧内容不是有效 JSON，无法格式化对比')
  }
  try {
    r = JSON.stringify(JSON.parse(r), null, 2)
  } catch {
    return ElMessage.error('右侧内容不是有效 JSON，无法格式化对比')
  }
  if (l.split('\n').length > 3000 || r.split('\n').length > 3000) {
    return ElMessage.warning('内容超过 3000 行，暂不支持对比')
  }
  leftCode.value = l
  rightCode.value = r
  diffRows.value = diffLines(l, r)
  const { add, del } = diffStat.value
  if (add === 0 && del === 0) ElMessage.success('对比完成：两侧内容完全一致')
  else ElMessage.success(`对比完成：发现 ${add + del} 处差异`)
}

const swapSides = () => {
  const t = leftCode.value
  leftCode.value = rightCode.value
  rightCode.value = t
  diffRows.value = []
}

const diffStat = computed(() => ({
  add: diffRows.value.filter((r) => r.type === 'add').length,
  del: diffRows.value.filter((r) => r.type === 'del').length,
}))

const visibleDiffRows = computed(() => (onlyDiff.value ? diffRows.value.filter((r) => r.type !== 'same') : diffRows.value))

const copyDiff = async () => {
  const text = diffRows.value
    .filter((r) => r.type !== 'same')
    .map((r) => (r.type === 'add' ? '+ ' : '- ') + r.text)
    .join('\n')
  if (!text) return ElMessage.warning('没有差异内容')
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('差异内容已复制')
  } catch {
    ElMessage.error('复制失败')
  }
}

const clearDiff = () => {
  diffRows.value = []
}

/* ================= Ctrl+F 全局拦截 ================= */
const onGlobalKeydown = (e) => {
  if ((e.ctrlKey || e.metaKey) && (e.key === 'f' || e.key === 'F')) {
    e.preventDefault()
    if (mode.value === 'single') {
      editorRef.value?.openSearch()
    } else {
      const ae = document.activeElement
      if (rightRef.value?.$el?.contains(ae)) rightRef.value.openSearch()
      else leftRef.value?.openSearch()
    }
  }
}

onMounted(() => document.addEventListener('keydown', onGlobalKeydown))
onBeforeUnmount(() => document.removeEventListener('keydown', onGlobalKeydown))
</script>

<style scoped>
.json-tool-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - var(--header-height));
  overflow: hidden;
}

.toolbar-card {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 14px 18px;
  margin-bottom: 14px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
}

.toolbar-hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-secondary);
}

.editor-card {
  flex: 1;
  min-height: 320px;
  padding: 12px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
}

.status-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-top: 12px;
  padding: 8px 18px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  font-size: 12px;
  color: var(--text-secondary);
}

.status-bar .st {
  display: flex;
  align-items: center;
  gap: 5px;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.status-bar .st.ok { color: var(--success-color); }
.status-bar .st.err { color: var(--danger-color); }
.status-bar .sp { white-space: nowrap; }

/* ===== 对比模式 ===== */
.compare-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  flex: 1;
  min-height: 260px;
}

.compare-pane {
  display: flex;
  flex-direction: column;
  padding: 12px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  min-width: 0;
}

.pane-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-regular);
  margin-bottom: 10px;
  padding-left: 8px;
  border-left: 3px solid var(--primary-color);
}

.pane-editor {
  flex: 1;
  min-height: 200px;
}

.diff-card {
  margin-top: 14px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  max-height: 40%;
}

.diff-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 18px;
  border-bottom: 1px solid var(--border-color);
}

.diff-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.diff-summary {
  display: flex;
  gap: 8px;
}

.diff-body {
  overflow: auto;
  padding: 6px 0;
  font: 12px/20px Consolas, 'Courier New', monospace;
}

.diff-row {
  display: flex;
  padding: 0 14px;
  white-space: pre;
}

.diff-row.same { color: var(--text-secondary); }
.diff-row.add { background: #f0f9eb; color: #529b2e; }
.diff-row.del { background: #fef0f0; color: #c45656; }

.diff-sign {
  width: 22px;
  flex-shrink: 0;
  text-align: center;
  user-select: none;
}

.diff-text {
  flex: 1;
}
</style>
