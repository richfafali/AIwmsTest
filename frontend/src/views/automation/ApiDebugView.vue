<template>
  <div class="page-container debug-page">
    <div class="debug-workspace">
      <!-- 左侧：接口集合树 -->
      <aside class="ws-side">
        <CollectionTree
          :systems="systems"
          :loading="collLoading"
          @select="openRequest"
          @create-folder="onCreateFolder"
          @add-request="onAddRequest"
          @rename-folder="onRenameFolder"
          @delete-folder="onDeleteFolder"
          @rename-request="onRenameRequest"
          @delete-request="onDeleteRequest"
        />
      </aside>

      <!-- 右侧：请求工作区 -->
      <section class="ws-main">
        <!-- 打开请求标签 -->
        <div class="req-tabs">
          <div
            v-for="(t, i) in tabs"
            :key="t.id"
            class="req-tab"
            :class="{ active: i === activeIdx }"
            @click="activeIdx = i"
          >
            <el-tag :type="methodTag(t.form.method)" size="small" effect="dark" class="tab-badge">
              {{ t.form.method }}
            </el-tag>
            <el-input
              v-if="editingTabId === t.id && editingSource === 'tab'"
              v-model="editingName"
              size="small"
              class="tab-name-input"
              @click.stop
              @keyup.enter="commitTabName(t)"
              @keyup.esc="cancelTabName"
              @blur="commitTabName(t)"
            />
            <span v-else class="tab-name" title="双击重命名" @dblclick.stop="startTabRename(t)">{{ t.name }}</span>
            <el-icon class="tab-close" @click.stop="closeTab(i)"><Close /></el-icon>
          </div>
          <el-icon class="tab-add" @click="newTab" title="新建请求"><Plus /></el-icon>
        </div>

        <!-- 面包屑 + 操作 -->
        <div class="ws-topbar">
          <el-breadcrumb separator="/" class="ws-crumb">
            <el-breadcrumb-item>接口调试</el-breadcrumb-item>
            <el-breadcrumb-item>{{ tab.form.system_name || '未分类' }}</el-breadcrumb-item>
            <el-breadcrumb-item v-if="tab.folderName">{{ tab.folderName }}</el-breadcrumb-item>
            <el-breadcrumb-item>
              <el-input
                v-if="editingTabId === tab.id && editingSource === 'crumb'"
                v-model="editingName"
                size="small"
                class="tab-name-input"
                @keyup.enter="commitTabName(tab)"
                @keyup.esc="cancelTabName"
                @blur="commitTabName(tab)"
              />
              <span v-else class="crumb-name" title="双击重命名" @dblclick="startTabRename(tab, 'crumb')">{{ tab.name }}</span>
            </el-breadcrumb-item>
          </el-breadcrumb>
          <div class="ws-actions">
            <span class="env-label">环境变量</span>
            <el-select v-model="tab.form.env_config_id" placeholder="选择环境" clearable class="env-sel-top">
              <el-option v-for="e in envs" :key="e.id" :label="e.name" :value="e.id" />
            </el-select>
            <el-button :icon="Clock" size="small" @click="openHistory">历史记录</el-button>
            <el-button type="primary" :icon="Collection" size="small" @click="openSaveDialog">保存到集合</el-button>
          </div>
        </div>

        <!-- 请求行 -->
        <el-card class="ws-card req-card" shadow="never">
          <div class="req-bar">
            <el-select v-model="tab.form.method" class="method-sel">
              <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
            </el-select>
            <el-input
              v-model="tab.form.url"
              class="url-input"
              placeholder="请求路径，如 /api/order/create（支持完整 URL）"
              @keyup.enter="handleSend"
            />
            <el-button type="primary" class="send-btn" :loading="sending" @click="handleSend">发送</el-button>
          </div>
          <div class="req-base">Base URL：{{ currentBase || '未选择环境' }}</div>

          <el-tabs v-model="reqTab" class="req-tabs-pane">
            <el-tab-pane name="params">
              <template #label>Params<span v-if="tab.form.params.length" class="tab-count"> {{ tab.form.params.length }}</span></template>
              <KeyValueEditor v-model="tab.form.params" />
            </el-tab-pane>
            <el-tab-pane name="headers">
              <template #label>Headers<span v-if="tab.form.headers.length" class="tab-count"> {{ tab.form.headers.length }}</span></template>
              <KeyValueEditor v-model="tab.form.headers" />
            </el-tab-pane>
            <el-tab-pane name="body">
              <template #label>Body</template>
              <el-radio-group v-model="tab.form.body_type" size="small" class="body-type-group">
                <el-radio-button v-for="b in bodyTypes" :key="b.value" :label="b.value">{{ b.label }}</el-radio-button>
              </el-radio-group>

              <el-input
                v-if="tab.form.body_type === 'json' || tab.form.body_type === 'raw'"
                v-model="tab.form.body"
                type="textarea"
                :rows="9"
                :placeholder="tab.form.body_type === 'json' ? '{\n  &quot;key&quot;: &quot;value&quot;\n}' : '原始请求体内容'"
                class="body-textarea"
              />
              <template v-else-if="tab.form.body_type === 'form' || tab.form.body_type === 'x-www-form'">
                <div class="kv-head">
                  <span class="kv-h-key">Key</span>
                  <span class="kv-h-value">Value</span>
                </div>
                <KeyValueEditor v-model="tab.form.form_data" />
                <div v-if="tab.form.body_type === 'form'" class="file-row">
                  <span class="file-key">file</span>
                  <el-upload
                    v-model:file-list="tab.fileList"
                    :auto-upload="false"
                    :limit="5"
                    :on-exceed="handleExceed"
                    class="file-upload"
                  >
                    <el-button size="small" :icon="Upload">选择文件</el-button>
                  </el-upload>
                  <span class="file-tip">（form-data 文件字段名：<el-input v-model="tab.form.file_field" size="small" class="field-input" />）</span>
                </div>
              </template>
              <div v-else-if="tab.form.body_type === 'binary'" class="binary-box">
                <el-upload
                  v-model:file-list="tab.fileList"
                  :auto-upload="false"
                  :limit="5"
                  :on-exceed="handleExceed"
                >
                  <el-button :icon="Upload">选择文件</el-button>
                </el-upload>
                <div class="binary-field">
                  上传字段名
                  <el-input v-model="tab.form.file_field" size="small" placeholder="file" class="field-input" />
                </div>
              </div>
              <span v-else class="body-hint">该请求不携带请求体</span>
            </el-tab-pane>
            <el-tab-pane name="assert">
              <template #label>断言<span v-if="tab.form.assert_rules.length" class="tab-count"> {{ tab.form.assert_rules.length }}</span></template>
              <AssertionEditor v-model="tab.form.assert_rules" />
            </el-tab-pane>
            <el-tab-pane name="extract">
              <template #label>提取变量<span v-if="tab.form.extract_rules.length" class="tab-count"> {{ tab.form.extract_rules.length }}</span></template>
              <div v-for="(row, idx) in tab.form.extract_rules" :key="idx" class="extract-row">
                <el-input v-model="row.name" placeholder="变量名" style="width: 200px" />
                <el-input v-model="row.path" placeholder="JSON 路径，如 data.orderNo" style="width: 320px" />
                <el-button :icon="Delete" circle size="small" type="danger" plain @click="removeExtract(idx)" />
              </div>
              <el-button :icon="Plus" size="small" @click="addExtract">添加变量</el-button>
            </el-tab-pane>
          </el-tabs>
        </el-card>

        <!-- 响应面板 -->
        <el-card class="ws-card resp-card" shadow="never">
          <div class="resp-head">
            <el-tabs v-model="respTab" class="resp-tabs">
              <el-tab-pane label="Body" name="body" />
              <el-tab-pane label="Headers" name="headers" />
              <el-tab-pane name="result">
                <template #label>测试结果<span v-if="tab.assertResults.length" class="tab-count"> {{ tab.assertResults.length }}</span></template>
              </el-tab-pane>
            </el-tabs>
            <div class="resp-meta">
              <template v-if="tab.resp">
                <el-tag :type="statusType(tab.resp.status)" size="small" effect="dark">
                  {{ tab.resp.status }} {{ statusText(tab.resp.status) }}
                </el-tag>
                <span class="resp-meta-text">{{ ((tab.resp.time_ms || 0) / 1000).toFixed(2) }} s</span>
                <span class="resp-meta-text">{{ formatSize(tab.resp.size) }}</span>
              </template>
              <span v-else class="resp-meta-text">尚未发送请求</span>
            </div>
          </div>

          <el-alert v-if="tab.resp && tab.resp.error" :title="tab.resp.error" type="error" show-icon :closable="false" class="resp-alert" />

          <div class="resp-body">
            <el-empty v-if="!tab.resp" description="发送请求后在此查看响应" :image-size="70" />
            <template v-else>
              <div v-show="respTab === 'body'">
                <div class="resp-view-toggle">
                  <el-radio-group v-model="respView" size="small">
                    <el-radio-button label="json">{ } JSON</el-radio-button>
                    <el-radio-button label="preview">Preview</el-radio-button>
                  </el-radio-group>
                  <el-button size="small" :icon="CopyDocument" @click="copyBody">复制</el-button>
                </div>
                <div class="code-block">
                  <div v-for="(line, i) in respLines" :key="i" class="code-line">
                    <span class="code-ln">{{ i + 1 }}</span>
                    <span class="code-lt">{{ line }}</span>
                  </div>
                </div>
              </div>
              <div v-show="respTab === 'headers'">
                <div v-for="(v, k) in (tab.resp.headers || {})" :key="k" class="header-line">
                  <span class="header-k">{{ k }}</span>
                  <span class="header-v">{{ v }}</span>
                </div>
                <el-empty v-if="!tab.resp.headers || !Object.keys(tab.resp.headers).length" description="无响应头" :image-size="56" />
              </div>
              <div v-show="respTab === 'result'">
                <el-empty v-if="!tab.assertResults.length" description="未配置断言" :image-size="56" />
                <div v-for="(r, i) in tab.assertResults" :key="i" class="assert-line" :class="r.pass === true ? 'ok' : r.pass === false ? 'fail' : 'skip'">
                  <el-icon><CircleCheck v-if="r.pass === true" /><CircleClose v-else-if="r.pass === false" /><Warning v-else /></el-icon>
                  <span class="assert-type">{{ r.type }}</span>
                  <span class="assert-target">{{ r.target || '-' }}</span>
                  <span class="assert-op">{{ r.operator }}</span>
                  <span class="assert-expected">{{ r.expected }}</span>
                  <span class="assert-actual">实际：{{ r.actual }}</span>
                </div>
              </div>
            </template>
          </div>
        </el-card>
      </section>
    </div>

    <!-- 底部：股票行情监控（可收缩，每秒刷新） -->
    <StockTicker />

    <!-- 调试历史 -->
    <el-drawer v-model="historyVisible" title="调试历史" size="680px">
      <el-table :data="historyList" v-loading="historyLoading" border style="width: 100%" @row-click="applyHistory">
        <el-table-column prop="method" label="方法" width="80" align="center" />
        <el-table-column prop="url" label="URL" min-width="200" show-overflow-tooltip />
        <el-table-column prop="body_type" label="Body" width="90" align="center" />
        <el-table-column prop="resp_status" label="状态码" width="80" align="center" />
        <el-table-column prop="resp_time_ms" label="耗时(ms)" width="90" align="center" />
        <el-table-column prop="created_at" label="时间" width="170" align="center" />
      </el-table>
      <template #footer>
        <el-button :icon="Delete" @click="handleClearHistory">清空历史</el-button>
      </template>
    </el-drawer>

    <!-- 保存到接口集合 -->
    <el-dialog v-model="saveVisible" title="保存到接口集合" width="480px">
      <el-form :model="saveForm" label-width="90px">
        <el-form-item label="所属系统" required>
          <el-select v-model="saveForm.system_name" style="width: 100%" @change="onSaveSystemChange">
            <el-option v-for="s in SCENARIO_SYSTEMS" :key="s.label" :label="s.label" :value="s.label" />
          </el-select>
        </el-form-item>
        <el-form-item label="文件夹" required>
          <div class="folder-pick">
            <el-select v-model="saveForm.folder_id" filterable placeholder="选择文件夹" style="flex: 1">
              <el-option v-for="f in saveFolders" :key="f.id" :label="f.name" :value="f.id" />
            </el-select>
            <el-button link type="primary" :icon="FolderAdd" @click="openFolderDialog(saveForm.system_name)">新建文件夹</el-button>
          </div>
        </el-form-item>
        <el-form-item label="请求名称" required>
          <el-input v-model="saveForm.name" placeholder="请输入请求名称" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="saveVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSaveToCollection">保存</el-button>
      </template>
    </el-dialog>

    <!-- 新建文件夹 -->
    <el-dialog v-model="folderVisible" title="新建文件夹" width="420px">
      <el-form :model="folderForm" label-width="90px">
        <el-form-item label="所属系统" required>
          <el-select v-model="folderForm.system_name" style="width: 100%">
            <el-option v-for="s in SCENARIO_SYSTEMS" :key="s.label" :label="s.label" :value="s.label" />
          </el-select>
        </el-form-item>
        <el-form-item label="文件夹名" required>
          <el-input v-model="folderForm.name" placeholder="请输入文件夹名称" @keyup.enter="handleCreateFolder" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="folderVisible = false">取消</el-button>
        <el-button type="primary" :loading="folderSaving" @click="handleCreateFolder">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Collection, Delete, Clock, Plus, Upload, Close, CopyDocument, FolderAdd,
  CircleCheck, CircleClose, Warning,
} from '@element-plus/icons-vue'
import CollectionTree from '../../components/automation/CollectionTree.vue'
import KeyValueEditor from '../../components/automation/KeyValueEditor.vue'
import AssertionEditor from '../../components/automation/AssertionEditor.vue'
import StockTicker from '../../components/automation/StockTicker.vue'
import { apiDebugApi } from '../../api/apiDebug'
import { envConfigApi } from '../../api/envConfig'
import { SCENARIO_SYSTEMS } from '../../constants/scenario'

const methods = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']
const bodyTypes = [
  { value: 'none', label: 'none' },
  { value: 'form', label: 'form-data' },
  { value: 'x-www-form', label: 'x-www-form-urlencoded' },
  { value: 'raw', label: 'raw' },
  { value: 'json', label: 'JSON' },
  { value: 'binary', label: 'binary' },
]

const envs = ref([])
const systems = ref([])
const collLoading = ref(false)
const reqTab = ref('params')
const respTab = ref('body')
const respView = ref('json')
const sending = ref(false)

const historyVisible = ref(false)
const historyLoading = ref(false)
const historyList = ref([])

const saveVisible = ref(false)
const saving = ref(false)
const folderVisible = ref(false)
const folderSaving = ref(false)
const folderForm = reactive({ system_name: 'OMS', name: '' })

// ===== 多请求标签 =====
const defaultForm = () => ({
  env_config_id: null,
  method: 'GET',
  url: '',
  headers: [],
  params: [],
  body_type: 'json',
  body: '',
  form_data: [],
  file_field: 'file',
  assert_rules: [],
  extract_rules: [],
  system_name: '',
})

let tabSeq = 0
const makeTab = (name) => ({
  id: ++tabSeq,
  name: name || 'New Request',
  requestId: null,
  folderId: null,
  folderName: '',
  form: defaultForm(),
  resp: null,
  historyId: null,
  assertResults: [],
  fileList: [],
})

const tabs = ref([makeTab()])
const activeIdx = ref(0)
// 兜底对象，避免极端情况下模板读取报错
const defaults = makeTab('New Request')
const tab = computed(() => tabs.value[activeIdx.value] || defaults)

const newTab = () => {
  const t = makeTab()
  t.form.env_config_id = envs.value[0] ? envs.value[0].id : null
  tabs.value.push(t)
  activeIdx.value = tabs.value.length - 1
}

const closeTab = (i) => {
  if (tabs.value.length === 1) {
    // 仅剩一个时重置为空请求
    tabs.value[0] = makeTab()
    activeIdx.value = 0
    return
  }
  tabs.value.splice(i, 1)
  if (activeIdx.value >= tabs.value.length) activeIdx.value = tabs.value.length - 1
  else if (activeIdx.value > i) activeIdx.value -= 1
}

// ===== 标签名称内联重命名（双击） =====
const editingTabId = ref(null)
const editingSource = ref('')
const editingName = ref('')

const focusNameInput = () => {
  nextTick(() => {
    const el = document.querySelector('.tab-name-input input')
    if (el) {
      el.focus()
      el.select()
    }
  })
}

const startTabRename = (t, source = 'tab') => {
  if (!t) return
  editingTabId.value = t.id
  editingSource.value = source
  editingName.value = t.name
  focusNameInput()
}

const cancelTabName = () => {
  editingTabId.value = null
  editingSource.value = ''
  editingName.value = ''
}

const commitTabName = async (t) => {
  // 回车/失焦可能重复触发，只处理一次
  if (editingTabId.value !== t.id) return
  const value = (editingName.value || '').trim()
  editingTabId.value = null
  editingSource.value = ''
  editingName.value = ''
  if (!value || value === t.name) return
  t.name = value
  if (!t.requestId) return
  try {
    await apiDebugApi.updateRequest(t.requestId, { name: value })
    ElMessage.success('已重命名')
    loadCollections()
  } catch (e) {
    // 拦截器已提示
  }
}

// ===== 接口集合 =====
const loadCollections = async () => {
  collLoading.value = true
  try {
    const res = await apiDebugApi.collections()
    systems.value = res.data.systems || []
  } finally {
    collLoading.value = false
  }
}

const findFolderName = (folderId) => {
  for (const sys of systems.value) {
    const f = (sys.folders || []).find((x) => x.id === folderId)
    if (f) return f.name
  }
  return ''
}

const openRequest = async (requestId) => {
  const exist = tabs.value.findIndex((t) => t.requestId === requestId)
  if (exist >= 0) {
    activeIdx.value = exist
    return
  }
  try {
    const res = await apiDebugApi.getRequest(requestId)
    const r = res.data
    const t = makeTab(r.name)
    t.requestId = r.id
    t.folderId = r.folder_id
    t.folderName = findFolderName(r.folder_id)
    Object.assign(t.form, {
      env_config_id: r.env_config_id || (envs.value[0] ? envs.value[0].id : null),
      method: r.method || 'GET',
      url: r.url || '',
      headers: r.headers || [],
      params: r.params || [],
      body_type: r.body_type || 'json',
      body: r.body || '',
      form_data: r.form_data || [],
      file_field: r.file_field || 'file',
      assert_rules: r.assert_rules || [],
      extract_rules: r.extract_rules || [],
      system_name: r.system_name || '',
    })
    tabs.value.push(t)
    activeIdx.value = tabs.value.length - 1
  } catch (e) {
    // 拦截器已提示
  }
}

// 文件夹三点菜单：新增请求（默认归属该文件夹所属系统）
const onAddRequest = async ({ folderId, systemName }) => {
  const res = await apiDebugApi.createRequest({
    folder_id: folderId,
    system_name: systemName || '',
    name: 'New Request',
    method: 'GET',
  })
  const r = res.data
  await loadCollections()
  const t = makeTab(r.name)
  t.requestId = r.id
  t.folderId = folderId
  t.folderName = findFolderName(folderId)
  t.form.system_name = r.system_name || systemName || ''
  t.form.env_config_id = envs.value[0] ? envs.value[0].id : null
  tabs.value.push(t)
  activeIdx.value = tabs.value.length - 1
  ElMessage.success('已新增请求')
}

const onCreateFolder = (payload) => openFolderDialog((payload || {}).systemName)

const openFolderDialog = (systemName) => {
  folderForm.system_name = systemName || 'OMS'
  folderForm.name = ''
  folderVisible.value = true
}

const handleCreateFolder = async () => {
  if (!folderForm.name.trim()) {
    ElMessage.warning('请输入文件夹名称')
    return
  }
  folderSaving.value = true
  try {
    const res = await apiDebugApi.createFolder({
      system_name: folderForm.system_name,
      name: folderForm.name.trim(),
    })
    ElMessage.success('文件夹已创建')
    folderVisible.value = false
    await loadCollections()
    // 若在「保存到集合」弹窗中新建，自动选中新文件夹
    if (saveVisible.value) {
      saveForm.system_name = folderForm.system_name
      saveForm.folder_id = res.data.id
    }
  } finally {
    folderSaving.value = false
  }
}

const onRenameFolder = async ({ id, name }) => {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的文件夹名称', '重命名文件夹', {
      inputValue: name, inputPattern: /\S+/, inputErrorMessage: '名称不能为空',
    })
    await apiDebugApi.updateFolder(id, { name: value })
    ElMessage.success('已重命名')
    loadCollections()
  } catch (e) {
    // 取消
  }
}

const onDeleteFolder = async ({ id, name }) => {
  try {
    await ElMessageBox.confirm(`确定删除文件夹「${name}」及其下全部请求？`, '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  await apiDebugApi.deleteFolder(id)
  ElMessage.success('已删除')
  tabs.value = tabs.value.filter((t) => t.folderId !== id)
  if (!tabs.value.length) {
    tabs.value = [makeTab()]
    activeIdx.value = 0
  } else if (activeIdx.value >= tabs.value.length) {
    activeIdx.value = tabs.value.length - 1
  }
  loadCollections()
}

const onRenameRequest = async ({ id, name }) => {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的请求名称', '重命名请求', {
      inputValue: name, inputPattern: /\S+/, inputErrorMessage: '名称不能为空',
    })
    await apiDebugApi.updateRequest(id, { name: value })
    const t = tabs.value.find((x) => x.requestId === id)
    if (t) t.name = value
    ElMessage.success('已重命名')
    loadCollections()
  } catch (e) {
    // 取消
  }
}

const onDeleteRequest = async ({ id, name }) => {
  try {
    await ElMessageBox.confirm(`确定删除请求「${name}」？`, '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  await apiDebugApi.deleteRequest(id)
  ElMessage.success('已删除')
  const idx = tabs.value.findIndex((t) => t.requestId === id)
  if (idx >= 0) closeTab(idx)
  loadCollections()
}

const currentBase = computed(() => {
  const e = envs.value.find((x) => x.id === tab.value.form.env_config_id)
  return e ? e.base_url : ''
})
const saveForm = reactive({ name: '', system_name: 'OMS', folder_id: null })
const saveFolders = computed(() => {
  const sys = systems.value.find((s) => s.system_name === saveForm.system_name)
  return sys ? sys.folders : []
})

const methodTag = (m) => ({
  POST: 'primary', GET: 'success', PUT: 'warning', DELETE: 'danger', PATCH: 'info',
}[m] || 'info')
const statusType = (s) => (s == null ? 'info' : s < 400 ? 'success' : 'danger')
const statusText = (s) => (s == null ? '' : s < 400 ? 'OK' : 'Error')
const formatSize = (b) => {
  if (b == null) return '0 B'
  if (b < 1024) return `${b} B`
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(2)} KB`
  return `${(b / 1024 / 1024).toFixed(2)} MB`
}

// ===== 响应体（带行号） =====
const respLines = computed(() => {
  const r = tab.value.resp
  if (!r) return []
  let text = r.text
  if (r.json !== null && r.json !== undefined) {
    try { text = JSON.stringify(r.json, null, 2) } catch (e) { /* keep text */ }
  }
  return String(text ?? '').split('\n')
})

const copyBody = async () => {
  try {
    await navigator.clipboard.writeText(respLines.value.join('\n'))
    ElMessage.success('已复制')
  } catch (e) {
    ElMessage.error('复制失败')
  }
}

// ===== 断言本地校验 =====
const getByPath = (obj, path) => {
  if (!path) return obj
  return path.split('.').reduce((o, k) => {
    if (o == null) return undefined
    const m = k.match(/^(.+)\[(\d+)\]$/)
    if (m) return o[m[1]] ? o[m[1]][Number(m[2])] : undefined
    return o[k]
  }, obj)
}

const cmp = (a, op, b) => {
  switch (op) {
    case '=': return String(a) === String(b)
    case '!=': return String(a) !== String(b)
    case '>=': return Number(a) >= Number(b)
    case '<=': return Number(a) <= Number(b)
    case '<': return Number(a) < Number(b)
    case 'contains': return String(a).includes(String(b))
    case 'not_contains': return !String(a).includes(String(b))
    case 'exists': return a !== undefined && a !== null
    case 'not_exists': return a === undefined || a === null
    case 'regex': try { return new RegExp(b).test(String(a)) } catch (e) { return false }
    default: return false
  }
}

const evalAssertions = (rules, resp) => (rules || [])
  .filter((r) => r.enabled !== false)
  .map((r) => {
    let actual = null
    let pass = null
    if (r.type === 'status') { actual = resp.status; pass = cmp(actual, r.operator, r.expected) }
    else if (r.type === 'time') { actual = resp.time_ms; pass = cmp(actual, r.operator, r.expected) }
    else if (r.type === 'text') { actual = resp.text; pass = cmp(actual, r.operator, r.expected) }
    else if (r.type === 'json') { actual = getByPath(resp.json, r.target); pass = cmp(actual, r.operator, r.expected) }
    // script 类型一期不执行，pass 保持 null
    return {
      ...r,
      actual: actual !== null && typeof actual === 'object' ? JSON.stringify(actual) : actual,
      pass,
    }
  })

// ===== 发送 =====
const buildPayload = () => ({
  method: tab.value.form.method,
  url: tab.value.form.url,
  headers: tab.value.form.headers,
  params: tab.value.form.params,
  body_type: tab.value.form.body_type,
  body: tab.value.form.body,
  form_data: tab.value.form.form_data,
  env_config_id: tab.value.form.env_config_id,
  file_field: tab.value.form.file_field,
  variables: {},
})

const handleSend = async () => {
  if (!tab.value.form.url) {
    ElMessage.warning('请输入请求 URL')
    return
  }
  sending.value = true
  try {
    const payload = buildPayload()
    const files = tab.value.fileList.map((f) => f.raw).filter(Boolean)
    const res = files.length
      ? await apiDebugApi.sendUpload(payload, files)
      : await apiDebugApi.send(payload)
    tab.value.resp = res.data.response
    tab.value.historyId = res.data.history_id
    tab.value.assertResults = evalAssertions(tab.value.form.assert_rules, res.data.response)
    respTab.value = 'body'
  } finally {
    sending.value = false
  }
}

const handleExceed = () => ElMessage.warning('最多上传 5 个文件')

const addExtract = () => tab.value.form.extract_rules.push({ name: '', path: '' })
const removeExtract = (idx) => tab.value.form.extract_rules.splice(idx, 1)

// ===== 历史记录 =====
const openHistory = () => {
  historyVisible.value = true
  loadHistory()
}

const loadHistory = async () => {
  historyLoading.value = true
  try {
    const res = await apiDebugApi.history({ limit: 50 })
    historyList.value = res.data.items || []
  } finally {
    historyLoading.value = false
  }
}

const applyHistory = (row) => {
  const t = tab.value
  t.form.method = row.method || 'GET'
  t.form.url = row.url || ''
  t.form.body_type = row.body_type || 'json'
  if (row.env_config_id) t.form.env_config_id = row.env_config_id
  historyVisible.value = false
  ElMessage.success('已回填到当前请求')
}

const handleClearHistory = async () => {
  await ElMessageBox.confirm('确定清空所有调试历史？', '提示', { type: 'warning' })
  const res = await apiDebugApi.clearHistory()
  ElMessage.success(res.message || '已清空')
  loadHistory()
}

// ===== 保存到接口集合 =====
const openSaveDialog = () => {
  saveForm.name = tab.value.name && tab.value.name !== 'New Request'
    ? tab.value.name
    : `${tab.value.form.method} ${tab.value.form.url}`.trim().slice(0, 100)
  saveForm.system_name = tab.value.form.system_name || 'OMS'
  const folders = saveFolders.value
  saveForm.folder_id = tab.value.folderId || (folders[0] ? folders[0].id : null)
  saveVisible.value = true
}

const onSaveSystemChange = () => {
  const folders = saveFolders.value
  saveForm.folder_id = folders[0] ? folders[0].id : null
}

const buildRequestBody = () => ({
  folder_id: saveForm.folder_id,
  system_name: saveForm.system_name,
  name: saveForm.name,
  method: tab.value.form.method,
  url: tab.value.form.url,
  headers: tab.value.form.headers,
  params: tab.value.form.params,
  body_type: tab.value.form.body_type,
  body: tab.value.form.body,
  form_data: tab.value.form.form_data,
  file_field: tab.value.form.file_field,
  env_config_id: tab.value.form.env_config_id,
  assert_rules: tab.value.form.assert_rules,
  extract_rules: tab.value.form.extract_rules,
})

const handleSaveToCollection = async () => {
  if (!saveForm.folder_id) {
    ElMessage.warning('请选择文件夹')
    return
  }
  if (!saveForm.name) {
    ElMessage.warning('请输入请求名称')
    return
  }
  saving.value = true
  try {
    const body = buildRequestBody()
    if (tab.value.requestId) {
      await apiDebugApi.updateRequest(tab.value.requestId, body)
    } else {
      const res = await apiDebugApi.createRequest(body)
      tab.value.requestId = res.data.id
    }
    tab.value.name = saveForm.name
    tab.value.folderId = saveForm.folder_id
    tab.value.folderName = findFolderName(saveForm.folder_id)
    tab.value.form.system_name = saveForm.system_name
    ElMessage.success('已保存到接口集合')
    saveVisible.value = false
    loadCollections()
  } finally {
    saving.value = false
  }
}

// ===== 初始化 =====
const loadEnvs = async () => {
  const res = await envConfigApi.list({ size: 500 })
  envs.value = res.data.items || []
  // 默认选中第一个环境
  if (envs.value.length) {
    tabs.value.forEach((t) => {
      if (!t.form.env_config_id) t.form.env_config_id = envs.value[0].id
    })
  }
}

onMounted(() => {
  loadEnvs()
  loadCollections()
})
</script>

<style scoped>
.debug-page {
  padding: 16px 20px 0;
  height: calc(100vh - var(--header-height, 56px));
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.debug-workspace {
  display: flex;
  gap: 12px;
  flex: 1;
  min-height: 0;
}
.ws-side {
  width: 300px;
  flex-shrink: 0;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  overflow: hidden;
}
.ws-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow-y: auto;
}

/* 请求标签 */
.req-tabs {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-bottom: 2px;
}
.req-tab {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 8px;
  background: #fff;
  box-shadow: var(--shadow-base);
  cursor: pointer;
  max-width: 220px;
  transition: all 0.2s ease;
  border: 1px solid transparent;
}
.req-tab:hover {
  border-color: rgba(64, 158, 255, 0.4);
}
.req-tab.active {
  border-color: var(--primary-color);
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.2);
}
.tab-badge {
  font-size: 10px;
  height: 18px;
  line-height: 18px;
  padding: 0 5px;
}
.tab-name {
  font-size: 12px;
  color: var(--text-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.crumb-name {
  cursor: text;
}
.tab-name-input {
  width: 120px;
}
.tab-name-input :deep(.el-input__wrapper) {
  padding: 0 6px;
}
.tab-close {
  font-size: 13px;
  color: #c0c4cc;
  border-radius: 50%;
  transition: all 0.2s ease;
}
.tab-close:hover {
  color: #f56c6c;
  background: rgba(245, 108, 108, 0.12);
}
.tab-add {
  font-size: 16px;
  color: #909399;
  cursor: pointer;
  padding: 6px;
  border-radius: 6px;
}
.tab-add:hover {
  color: var(--primary-color);
  background: rgba(64, 158, 255, 0.1);
}

/* 顶部栏 */
.ws-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.ws-crumb {
  font-size: 13px;
}
.ws-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.folder-pick {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

/* 请求卡片 */
.ws-card {
  margin-bottom: 0;
}
.req-card,
.resp-card {
  border-radius: var(--radius-base);
}
.req-bar {
  display: flex;
  align-items: center;
  gap: 8px;
}
.method-sel {
  width: 110px;
  flex-shrink: 0;
}
.env-label {
  font-size: 12px;
  color: var(--text-secondary);
}
.env-sel-top {
  width: 190px;
  flex-shrink: 0;
}
.url-input {
  flex: 1;
  min-width: 200px;
}
.send-btn {
  flex-shrink: 0;
}
.req-base {
  margin: 8px 0 4px;
  font-size: 12px;
  color: var(--text-secondary);
  word-break: break-all;
}
.req-tabs-pane {
  margin-top: 4px;
}
.tab-count {
  color: var(--primary-color);
  font-size: 11px;
}
.body-type-group {
  margin-bottom: 12px;
}
.body-textarea :deep(.el-textarea__inner) {
  font-family: Consolas, Monaco, monospace;
  font-size: 13px;
}
.kv-head {
  display: flex;
  gap: 8px;
  padding-left: 28px;
  margin-bottom: 6px;
  font-size: 12px;
  color: var(--text-secondary);
}
.kv-h-key {
  flex: 0 0 200px;
}
.kv-h-value {
  flex: 1;
}
.file-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 10px;
  flex-wrap: wrap;
}
.file-key {
  font-size: 13px;
  color: var(--text-regular);
  font-family: Consolas, Monaco, monospace;
}
.file-tip {
  font-size: 12px;
  color: var(--text-secondary);
  display: flex;
  align-items: center;
  gap: 6px;
}
.field-input {
  width: 120px;
}
.binary-box {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}
.binary-field {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-regular);
}
.extract-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.body-hint {
  color: var(--text-secondary);
  font-size: 13px;
}

/* 响应面板 */
.resp-card {
  flex: 1;
  min-height: 240px;
  display: flex;
  flex-direction: column;
}
.resp-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.resp-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--border-color);
  padding-bottom: 4px;
  margin-bottom: 10px;
}
.resp-tabs {
  flex: 1;
}
.resp-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
.resp-meta-text {
  font-size: 12px;
  color: var(--text-regular);
}
.resp-alert {
  margin-bottom: 8px;
}
.resp-body {
  flex: 1;
  min-height: 0;
  overflow: auto;
}
.resp-view-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}
.code-block {
  border: 1px solid var(--border-color);
  border-radius: 6px;
  background: #fafcff;
  padding: 8px 0;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.7;
  max-height: 400px;
  overflow: auto;
}
.code-line {
  display: flex;
  padding: 0 10px;
}
.code-ln {
  flex: 0 0 34px;
  text-align: right;
  padding-right: 10px;
  color: #b6bcc6;
  user-select: none;
}
.code-lt {
  flex: 1;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
}
.header-line {
  display: flex;
  gap: 12px;
  padding: 5px 8px;
  border-bottom: 1px dashed var(--border-color);
  font-size: 12px;
}
.header-k {
  flex: 0 0 220px;
  color: var(--primary-color);
  font-weight: 600;
  word-break: break-all;
}
.header-v {
  flex: 1;
  color: var(--text-regular);
  word-break: break-all;
}
.assert-line {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px;
  border-radius: 6px;
  margin-bottom: 6px;
  font-size: 12px;
  background: #fafbfc;
}
.assert-line.ok {
  background: rgba(103, 194, 58, 0.1);
  color: #529b2e;
}
.assert-line.fail {
  background: rgba(245, 108, 108, 0.1);
  color: #c45656;
}
.assert-line.skip {
  background: rgba(144, 147, 153, 0.1);
  color: #909399;
}
.assert-type {
  font-weight: 600;
}
.assert-actual {
  margin-left: auto;
  color: var(--text-secondary);
}
</style>
