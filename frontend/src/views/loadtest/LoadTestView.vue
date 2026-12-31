<template>
  <div class="page-container loadtest-page">
    <div class="page-header">
      <h2>接口压测</h2>
      <div class="page-header-right">
        <el-tag v-if="result" :type="statusInfo.type" effect="light" round class="status-tag">
          {{ statusInfo.text }}
        </el-tag>
        <el-button
          v-if="isRunning"
          type="danger"
          :icon="VideoPause"
          :loading="stopping"
          @click="stopTask"
        >停止压测</el-button>
      </div>
    </div>

    <div class="lt-flow">
      <div class="top-layout">
        <!-- ============ 左侧：接口集合 ============ -->
        <div class="panel collection-panel">
          <div class="collection-head">
            <span class="collection-title">接口集合</span>
            <div class="collection-tools">
              <el-tooltip content="新建文件夹" placement="top">
                <el-button link :icon="FolderAdd" @click="openFolderDialog()" />
              </el-tooltip>
              <el-tooltip content="刷新" placement="top">
                <el-button link :icon="Refresh" :loading="collectionsLoading" @click="loadCollections" />
              </el-tooltip>
            </div>
          </div>
          <el-tree
            v-if="collectionTree.length"
            :data="collectionTree"
            node-key="key"
            :props="{ label: 'label', children: 'children' }"
            :expand-on-click-node="false"
            default-expand-all
            highlight-current
            class="collection-tree"
          >
            <template #default="{ data }">
              <div class="tree-node" @click="handleNodeClick(data)">
                <span class="tree-label">
                  <el-icon :size="14"><component :is="nodeIcon(data)" /></el-icon>
                  <span class="tree-text">{{ data.label }}</span>
                  <el-tag v-if="data.type === 'request'" size="small" effect="plain" class="method-tag">{{ data.raw.method }}</el-tag>
                </span>
                <el-dropdown trigger="click" @command="(cmd) => handleNodeCommand(cmd, data)">
                  <el-button link :icon="MoreFilled" class="tree-more" @click.stop />
                  <template #dropdown>
                    <el-dropdown-menu>
                      <template v-if="data.type === 'system'">
                        <el-dropdown-item command="addFolder">新建文件夹</el-dropdown-item>
                      </template>
                      <template v-else-if="data.type === 'folder'">
                        <el-dropdown-item command="saveHere">保存当前接口到此文件夹</el-dropdown-item>
                        <el-dropdown-item command="rename">重命名文件夹</el-dropdown-item>
                        <el-dropdown-item command="delete" divided>删除文件夹</el-dropdown-item>
                      </template>
                      <template v-else>
                        <el-dropdown-item command="load">加载此接口</el-dropdown-item>
                        <el-dropdown-item command="delete" divided>删除接口</el-dropdown-item>
                      </template>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </template>
          </el-tree>
          <el-empty v-else description="暂无保存的接口" :image-size="60" />
        </div>

        <!-- ============ 右侧：压测配置 ============ -->
        <div class="panel cfg-panel">
          <div class="panel-title">
            <el-icon><Setting /></el-icon>
            <span>压测配置</span>
            <el-button size="small" :icon="Collection" class="save-btn" @click="openSaveDialog()">保存到集合</el-button>
          </div>

        <el-form label-position="top" class="cfg-form">
          <div class="cfg-req-row">
            <el-form-item label="请求方法" class="method-item">
              <el-select v-model="form.method">
                <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
            <el-form-item label="接口地址" class="url-item">
              <el-input v-model="form.url" placeholder="https://host/path" clearable />
            </el-form-item>
            <el-form-item label="请求超时（秒）" class="timeout-item">
              <el-input-number v-model="form.timeout" :min="1" :max="120" controls-position="right" />
            </el-form-item>
          </div>

          <el-collapse v-model="advancedOpen" class="cfg-collapse">
            <el-collapse-item name="headers" title="请求头 / 查询参数">
              <div class="sub-label">请求头 Headers</div>
              <KeyValueEditor v-model="form.headers" />
              <div class="sub-label">查询参数 Params</div>
              <KeyValueEditor v-model="form.params" />
            </el-collapse-item>
            <el-collapse-item name="body" title="请求体 Body">
              <el-select v-model="form.body_type" size="small" style="width: 140px">
                <el-option label="无" value="none" />
                <el-option label="JSON" value="json" />
                <el-option label="Raw 文本" value="raw" />
              </el-select>
              <el-input
                v-if="form.body_type !== 'none'"
                v-model="form.body"
                type="textarea"
                :rows="5"
                class="body-input"
                :placeholder="form.body_type === 'json' ? '{\n  &quot;key&quot;: &quot;value&quot;\n}' : '原始请求体内容'"
              />
            </el-collapse-item>
          </el-collapse>

          <div class="cfg-section">
            <div class="section-label">压测类型</div>
            <div class="type-cards">
              <div
                v-for="t in testTypes"
                :key="t.value"
                class="type-card"
                :class="{ active: form.test_type === t.value }"
                @click="form.test_type = t.value"
              >
                <div class="type-card-head">
                  <el-icon :size="18"><component :is="t.icon" /></el-icon>
                  <span>{{ t.title }}</span>
                </div>
                <div class="type-card-desc">{{ t.desc }}</div>
              </div>
            </div>
          </div>

          <div class="cfg-bottom">
            <div class="param-row">
              <el-form-item label="并发数">
                <el-input-number v-model="form.concurrency" :min="1" :max="200" controls-position="right" />
              </el-form-item>
              <el-form-item v-if="form.test_type !== 'sustained'" label="总请求数">
                <el-input-number v-model="form.total_requests" :min="1" :max="200000" :step="50" controls-position="right" />
              </el-form-item>
              <el-form-item v-else label="持续时长（秒）">
                <el-input-number v-model="form.duration" :min="1" :max="3600" :step="10" controls-position="right" />
              </el-form-item>
              <el-form-item v-if="form.test_type === 'peak'" label="爬坡时长（秒）">
                <el-input-number v-model="form.ramp_seconds" :min="0" :max="600" :step="5" controls-position="right" />
              </el-form-item>
              <el-form-item label="线程启动间隔（ms）">
                <el-input-number v-model="form.thread_interval_ms" :min="0" :max="10000" :step="100" controls-position="right" />
              </el-form-item>
            </div>
            <div class="cfg-actions">
              <el-button
                type="primary"
                size="large"
                class="start-btn"
                :icon="VideoPlay"
                :loading="starting"
                :disabled="isRunning"
                @click="startTask"
              >开始压测</el-button>
              <div class="cfg-tip">
                <el-icon><WarningFilled /></el-icon>
                <span>压测会真实向目标地址发送请求，请避免对生产环境直接施压。</span>
              </div>
            </div>
          </div>
        </el-form>
        </div>
      </div>

      <!-- ============ 压测结果 ============ -->
      <template v-if="result">
        <!-- 运行状态 -->
        <div class="panel run-panel">
          <div class="run-head">
            <div class="run-info">
              <span class="run-type">{{ typeLabel }}</span>
              <span class="run-url">{{ result.config.method }} {{ result.config.url }}</span>
            </div>
            <span class="run-time">{{ result.started_at || '—' }} 至 {{ result.finished_at || '进行中' }}</span>
          </div>
          <el-progress
            :percentage="progressPercent"
            :status="progressStatus"
            :stroke-width="12"
            striped
            :striped-flow="isRunning"
          />
          <div class="run-meta">
            <span>已发送 <b>{{ result.progress.sent }}</b></span>
            <span>已完成 <b>{{ result.metrics.total }}</b><template v-if="result.progress.total"> / {{ result.progress.total }}</template></span>
            <span>成功 <b class="ok">{{ result.metrics.success }}</b></span>
            <span>失败 <b class="err">{{ result.metrics.failed }}</b></span>
            <span>并发 <b>{{ result.config.concurrency }}</b></span>
            <span>耗时 <b>{{ result.progress.elapsed }}s</b><template v-if="result.progress.duration"> / {{ result.progress.duration }}s</template></span>
          </div>
          <div v-if="result.threads && result.threads.length" class="thread-list">
            <span class="thread-title">线程启动时间</span>
            <div class="thread-chips">
              <span v-for="t in result.threads" :key="t.index" class="thread-chip">
                线程{{ t.index }} · {{ t.start_offset_ms === null ? '未启动' : `${t.start_offset_ms}ms` }} · {{ t.requests }} 次
              </span>
            </div>
          </div>
          <div v-if="result.error" class="run-error">{{ result.error }}</div>
        </div>

        <!-- 指标卡 -->
        <div class="metrics-grid">
          <div v-for="m in metricCards" :key="m.label" class="metric-card">
            <div class="metric-label">{{ m.label }}</div>
            <div class="metric-value" :class="m.cls">{{ m.value }}</div>
            <div class="metric-sub">{{ m.sub }}</div>
          </div>
        </div>

        <!-- 趋势图 -->
        <div class="panel">
          <div class="panel-title">
            <el-icon><DataLine /></el-icon>
            <span>实时趋势（QPS / 平均响应时间）</span>
          </div>
          <div v-show="timeline.length" ref="chartRef" class="chart-box"></div>
          <el-empty v-show="!timeline.length" description="暂无压测数据" :image-size="60" />
        </div>

        <!-- 状态码与错误 -->
        <div class="detail-grid">
          <div class="panel">
            <div class="panel-title">
              <el-icon><Histogram /></el-icon>
              <span>状态码分布</span>
            </div>
            <div v-if="result.status_dist.length" class="code-list">
              <div v-for="item in result.status_dist" :key="item.code" class="code-row">
                <span class="code-tag" :class="codeClass(item.code)">{{ item.code }}</span>
                <div class="code-bar">
                  <div class="code-bar-inner" :class="codeClass(item.code)" :style="{ width: codePercent(item.count) + '%' }"></div>
                </div>
                <span class="code-count">{{ item.count }}</span>
              </div>
            </div>
            <el-empty v-else description="暂无数据" :image-size="54" />
          </div>

          <div class="panel">
            <div class="panel-title">
              <el-icon><WarningFilled /></el-icon>
              <span>错误信息 TOP10</span>
            </div>
            <el-table v-if="result.errors.length" :data="result.errors" size="small" max-height="220">
              <el-table-column prop="message" label="错误信息" show-overflow-tooltip />
              <el-table-column prop="count" label="次数" width="80" align="right" />
            </el-table>
            <el-empty v-else description="无错误" :image-size="54" />
          </div>
        </div>
      </template>

      <div v-else class="panel empty-panel">
        <el-empty :image-size="100">
          <template #description>
            <div class="empty-desc">
              <p>配置上方请求与压测参数后开始压测</p>
              <p class="empty-sub">支持正常负载、峰值负载、持续负载三种压测模式</p>
            </div>
          </template>
        </el-empty>
        <div class="empty-guide">
          <div v-for="t in testTypes" :key="t.value" class="guide-item">
            <el-icon :size="20"><component :is="t.icon" /></el-icon>
            <div>
              <div class="guide-title">{{ t.title }}</div>
              <div class="guide-desc">{{ t.desc }}</div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 保存接口到集合 -->
    <el-dialog v-model="saveVisible" title="保存接口到集合" width="480px">
      <el-form label-width="96px">
        <el-form-item label="接口名称" required>
          <el-input v-model="saveForm.name" placeholder="请输入接口名称" />
        </el-form-item>
        <el-form-item label="所属文件夹" required>
          <el-select v-model="saveForm.folder_id" filterable placeholder="请选择文件夹" style="width: 100%">
            <el-option v-for="f in folderOptions" :key="f.id" :label="f.label" :value="f.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="currentRequestId" label="保存方式">
          <el-radio-group v-model="saveForm.mode">
            <el-radio label="overwrite">覆盖当前接口</el-radio>
            <el-radio label="new">另存为新接口</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="saveVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 新建文件夹 -->
    <el-dialog v-model="folderVisible" title="新建文件夹" width="440px">
      <el-form label-width="96px">
        <el-form-item label="所属系统" required>
          <el-select
            v-model="folderForm.system_name"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入系统名称"
            style="width: 100%"
          >
            <el-option v-for="s in systemNames" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="文件夹名" required>
          <el-input v-model="folderForm.name" placeholder="请输入文件夹名称" @keyup.enter="handleCreateFolder" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="folderVisible = false">取消</el-button>
        <el-button type="primary" :loading="folderSaving" @click="handleCreateFolder">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as echarts from 'echarts'
import {
  VideoPlay, VideoPause, Setting, WarningFilled, DataLine, Histogram,
  Odometer, TrendCharts, Timer, FolderAdd, Refresh, MoreFilled,
  Folder, FolderOpened, Document, Collection,
} from '@element-plus/icons-vue'
import KeyValueEditor from '../../components/automation/KeyValueEditor.vue'
import { loadTestApi } from '../../api/loadTest'
import { apiDebugApi } from '../../api/apiDebug'

const methods = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'HEAD', 'OPTIONS']

const testTypes = [
  { value: 'normal', title: '正常负载', desc: '固定并发稳定施压，验证日常负载下的接口表现', icon: Odometer },
  { value: 'peak', title: '峰值负载', desc: '并发逐步爬坡至峰值，观察接口极限承载能力', icon: TrendCharts },
  { value: 'sustained', title: '持续负载', desc: '固定并发持续施压指定时长，检查长时间稳定性', icon: Timer },
]

const form = reactive({
  method: 'GET',
  url: '',
  headers: [{ key: '', value: '', enabled: true }],
  params: [{ key: '', value: '', enabled: true }],
  body_type: 'none',
  body: '',
  test_type: 'normal',
  concurrency: 10,
  total_requests: 100,
  duration: 60,
  ramp_seconds: 10,
  thread_interval_ms: 0,
  timeout: 10,
})
const advancedOpen = ref(['headers', 'body'])

const result = ref(null)
const taskId = ref('')
const starting = ref(false)
const stopping = ref(false)
let timer = null

// ===== 接口集合 =====
const collectionsLoading = ref(false)
const collectionSystems = ref([])
const currentRequestId = ref(null)
const currentRequestName = ref('')
const saveVisible = ref(false)
const saving = ref(false)
const saveForm = reactive({ name: '', folder_id: null, mode: 'overwrite' })
const folderVisible = ref(false)
const folderSaving = ref(false)
const folderForm = reactive({ system_name: '', name: '' })

const collectionTree = computed(() => collectionSystems.value.map((s, si) => ({
  key: `s-${si}-${s.system_name}`,
  label: s.system_name,
  type: 'system',
  raw: s,
  children: (s.folders || []).map((f) => ({
    key: `f-${f.id}`,
    label: f.name,
    type: 'folder',
    raw: f,
    children: (f.requests || []).map((r) => ({
      key: `r-${r.id}`,
      label: r.name,
      type: 'request',
      raw: r,
    })),
  })),
})))

const folderOptions = computed(() => {
  const list = []
  collectionSystems.value.forEach((s) => {
    (s.folders || []).forEach((f) => {
      list.push({ id: f.id, label: `${s.system_name} / ${f.name}`, system_name: s.system_name })
    })
  })
  return list
})
const systemNames = computed(() => collectionSystems.value.map((s) => s.system_name))

const isRunning = computed(() => ['created', 'running', 'stopping'].includes(result.value?.status))
const typeLabel = computed(() => testTypes.find((t) => t.value === result.value?.config?.test_type)?.title || '压测')
const timeline = computed(() => result.value?.timeline || [])
const progressPercent = computed(() => result.value?.progress?.percent ?? 0)

const progressStatus = computed(() => {
  const st = result.value?.status
  if (st === 'finished') return 'success'
  if (st === 'failed') return 'exception'
  return ''
})

const STATUS_MAP = {
  created: { text: '待启动', type: 'info' },
  running: { text: '压测中', type: 'primary' },
  stopping: { text: '正在停止', type: 'warning' },
  finished: { text: '已完成', type: 'success' },
  stopped: { text: '已停止', type: 'info' },
  failed: { text: '压测异常', type: 'danger' },
}
const statusInfo = computed(() => STATUS_MAP[result.value?.status] || { text: '未知', type: 'info' })

const metricCards = computed(() => {
  const m = result.value?.metrics || {}
  return [
    { label: 'QPS', value: m.qps ?? 0, sub: '每秒完成请求数', cls: 'blue' },
    { label: '平均响应时间', value: `${m.avg_ms ?? 0} ms`, sub: `最小 ${m.min_ms ?? 0} ms`, cls: 'blue' },
    { label: 'P95 响应时间', value: `${m.p95_ms ?? 0} ms`, sub: `P90 ${m.p90_ms ?? 0} / P99 ${m.p99_ms ?? 0} ms`, cls: 'orange' },
    { label: '成功率', value: `${m.success_rate ?? 0}%`, sub: `成功 ${m.success ?? 0} / 失败 ${m.failed ?? 0}`, cls: m.success_rate >= 99 ? 'green' : 'red' },
    { label: '最大响应时间', value: `${m.max_ms ?? 0} ms`, sub: `P50 ${m.p50_ms ?? 0} ms`, cls: 'orange' },
    { label: '完成请求数', value: m.total ?? 0, sub: `总请求 ${result.value?.progress?.total ?? '—'}`, cls: 'blue' },
  ]
})

const codePercent = (count) => {
  const max = Math.max(...(result.value?.status_dist || []).map((i) => i.count), 1)
  return Math.round((count / max) * 100)
}
const codeClass = (code) => {
  if (code === 'ERR') return 'gray'
  const n = Number(code)
  if (n >= 200 && n < 300) return 'green'
  if (n >= 300 && n < 400) return 'blue'
  if (n >= 400 && n < 500) return 'orange'
  if (n >= 500) return 'red'
  return 'gray'
}

/* ================= 轮询 ================= */
const stopPolling = () => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}
const fetchDetail = async () => {
  if (!taskId.value) return
  try {
    const res = await loadTestApi.detail(taskId.value)
    result.value = res.data
    if (['finished', 'stopped', 'failed'].includes(res.data.status)) {
      stopPolling()
      stopping.value = false
      if (res.data.status === 'finished') ElMessage.success('压测完成')
      else if (res.data.status === 'failed') ElMessage.error(res.data.error || '压测异常结束')
      else ElMessage.info('压测已停止')
    }
  } catch {
    stopPolling()
  }
}
const startPolling = () => {
  stopPolling()
  timer = setInterval(fetchDetail, 800)
}

const rowsToDict = (rows) => {
  const out = {}
  ;(rows || []).forEach((r) => {
    const key = (r.key || '').trim()
    if (!key || r.enabled === false) return
    out[key] = r.value ?? ''
  })
  return out
}

const startTask = async () => {
  const url = form.url.trim()
  if (!url) return ElMessage.warning('请填写接口地址')
  if (!/^https?:\/\//i.test(url)) return ElMessage.warning('接口地址需以 http:// 或 https:// 开头')
  if (form.body_type === 'json' && (form.body || '').trim()) {
    try {
      JSON.parse(form.body)
    } catch {
      return ElMessage.error('请求体不是合法的 JSON')
    }
  }
  starting.value = true
  try {
    const res = await loadTestApi.start({
      test_type: form.test_type,
      method: form.method,
      url,
      headers: rowsToDict(form.headers),
      params: rowsToDict(form.params),
      body_type: form.body_type,
      body: form.body_type === 'none' ? null : form.body,
      concurrency: form.concurrency,
      total_requests: form.total_requests,
      duration: form.duration,
      ramp_seconds: form.ramp_seconds,
      thread_interval_ms: form.thread_interval_ms,
      timeout: form.timeout,
    })
    result.value = res.data
    taskId.value = res.data.id
    startPolling()
    ElMessage.success('压测任务已启动')
  } catch (e) {
    // 错误提示由 http 拦截器统一处理
  } finally {
    starting.value = false
  }
}

const stopTask = async () => {
  if (!taskId.value) return
  stopping.value = true
  try {
    await loadTestApi.stop(taskId.value)
    ElMessage.info('正在停止压测...')
  } catch {
    stopping.value = false
  }
}

/* ================= 接口集合 ================= */
const toRows = (obj) => {
  let data = obj
  if (typeof data === 'string') {
    try {
      data = JSON.parse(data)
    } catch {
      data = {}
    }
  }
  const rows = Object.entries(data || {}).map(([key, value]) => ({
    key,
    value: typeof value === 'string' ? value : JSON.stringify(value),
    enabled: true,
  }))
  return rows.length ? rows : [{ key: '', value: '', enabled: true }]
}

const loadCollections = async () => {
  collectionsLoading.value = true
  try {
    const res = await apiDebugApi.collections()
    collectionSystems.value = res.data.systems || []
  } finally {
    collectionsLoading.value = false
  }
}

const nodeIcon = (data) => (data.type === 'system' ? FolderOpened : data.type === 'folder' ? Folder : Document)

const loadRequest = async (id) => {
  try {
    const res = await apiDebugApi.getRequest(id)
    const r = res.data
    currentRequestId.value = r.id
    currentRequestName.value = r.name
    form.method = r.method || 'GET'
    form.url = r.url || ''
    form.headers = toRows(r.headers)
    form.params = toRows(r.params)
    form.body = r.body || ''
    form.body_type = !r.body ? 'none' : (r.body_type === 'json' ? 'json' : 'raw')
    ElMessage.success(`已加载接口：${r.name}`)
  } catch {
    // 错误提示由 http 拦截器统一处理
  }
}

const handleNodeClick = (data) => {
  if (data.type === 'request') loadRequest(data.raw.id)
}

const openFolderDialog = (systemName = '') => {
  folderForm.system_name = systemName || systemNames.value[0] || ''
  folderForm.name = ''
  folderVisible.value = true
}

const handleCreateFolder = async () => {
  if (!folderForm.system_name) return ElMessage.warning('请选择所属系统')
  if (!folderForm.name.trim()) return ElMessage.warning('请输入文件夹名称')
  folderSaving.value = true
  try {
    await apiDebugApi.createFolder({ system_name: folderForm.system_name, name: folderForm.name.trim() })
    folderVisible.value = false
    await loadCollections()
    ElMessage.success('文件夹已创建')
  } finally {
    folderSaving.value = false
  }
}

const openSaveDialog = (folderId = null) => {
  saveForm.name = currentRequestName.value || `${form.method} ${form.url.trim()}`.trim()
  saveForm.folder_id = folderId || folderOptions.value[0]?.id || null
  saveForm.mode = 'overwrite'
  saveVisible.value = true
}

const handleSave = async () => {
  const name = saveForm.name.trim()
  if (!name) return ElMessage.warning('请输入接口名称')
  if (!saveForm.folder_id) return ElMessage.warning('请选择所属文件夹')
  if (!form.url.trim()) return ElMessage.warning('请先填写接口地址')
  const folder = folderOptions.value.find((f) => f.id === saveForm.folder_id)
  const payload = {
    folder_id: saveForm.folder_id,
    system_name: folder?.system_name || '',
    name,
    method: form.method,
    url: form.url.trim(),
    headers: rowsToDict(form.headers),
    params: rowsToDict(form.params),
    body_type: form.body_type,
    body: form.body_type === 'none' ? '' : (form.body || ''),
  }
  saving.value = true
  try {
    if (currentRequestId.value && saveForm.mode === 'overwrite') {
      await apiDebugApi.updateRequest(currentRequestId.value, payload)
    } else {
      const res = await apiDebugApi.createRequest(payload)
      currentRequestId.value = res.data.id
    }
    currentRequestName.value = name
    saveVisible.value = false
    await loadCollections()
    ElMessage.success('已保存到接口集合')
  } finally {
    saving.value = false
  }
}

const handleNodeCommand = async (cmd, data) => {
  if (cmd === 'load') return loadRequest(data.raw.id)
  if (cmd === 'addFolder') return openFolderDialog(data.raw.system_name)
  if (cmd === 'saveHere') return openSaveDialog(data.raw.id)
  if (cmd === 'rename') {
    try {
      const { value } = await ElMessageBox.prompt('请输入新的文件夹名称', '重命名文件夹', {
        inputValue: data.raw.name,
        confirmButtonText: '确定',
        cancelButtonText: '取消',
      })
      if (!value || !value.trim()) return ElMessage.warning('文件夹名称不能为空')
      await apiDebugApi.updateFolder(data.raw.id, { name: value.trim() })
      await loadCollections()
      ElMessage.success('已重命名')
    } catch {
      // 取消操作
    }
    return
  }
  if (cmd === 'delete') {
    const isFolder = data.type === 'folder'
    try {
      await ElMessageBox.confirm(
        isFolder ? `确定删除文件夹「${data.raw.name}」及其下全部接口？` : `确定删除接口「${data.raw.name}」？`,
        '提示',
        { type: 'warning' },
      )
      if (isFolder) {
        await apiDebugApi.deleteFolder(data.raw.id)
      } else {
        await apiDebugApi.deleteRequest(data.raw.id)
        if (currentRequestId.value === data.raw.id) {
          currentRequestId.value = null
          currentRequestName.value = ''
        }
      }
      await loadCollections()
      ElMessage.success('已删除')
    } catch {
      // 取消操作
    }
  }
}

/* ================= 图表 ================= */
const chartRef = ref(null)
let chart = null

const renderChart = () => {
  if (!chartRef.value) return
  if (!chart) chart = echarts.init(chartRef.value)
  const rows = timeline.value
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['QPS', '平均响应时间'], right: 10, top: 0, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
    grid: { left: 52, right: 58, top: 42, bottom: 32 },
    xAxis: {
      type: 'category',
      boundaryGap: true,
      data: rows.map((i) => `${i.second}s`),
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: { color: '#909399' },
    },
    yAxis: [
      { type: 'value', name: 'QPS', nameTextStyle: { color: '#909399' }, axisLabel: { color: '#909399' }, splitLine: { lineStyle: { color: '#f0f2f5' } } },
      { type: 'value', name: 'ms', nameTextStyle: { color: '#909399' }, axisLabel: { color: '#909399' }, splitLine: { show: false } },
    ],
    series: [
      {
        name: 'QPS', type: 'bar', barMaxWidth: 16,
        data: rows.map((i) => i.qps),
        itemStyle: { color: '#409eff', borderRadius: [3, 3, 0, 0] },
      },
      {
        name: '平均响应时间', type: 'line', smooth: true, yAxisIndex: 1, symbol: 'circle', symbolSize: 4,
        data: rows.map((i) => i.avg_ms),
        itemStyle: { color: '#e6a23c' },
        lineStyle: { width: 2 },
      },
    ],
  }, true)
  chart.resize()
}

const resizeChart = () => chart && chart.resize()

watch(timeline, () => nextTick(renderChart), { deep: true })

onMounted(() => {
  window.addEventListener('resize', resizeChart)
  loadCollections()
})

onBeforeUnmount(() => {
  stopPolling()
  window.removeEventListener('resize', resizeChart)
  if (chart) {
    chart.dispose()
    chart = null
  }
})
</script>

<style scoped>
.loadtest-page {
  display: block;
}

.status-tag {
  margin-right: 12px;
}

.lt-flow {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.top-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 16px;
  align-items: stretch;
}

.collection-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  max-height: 640px;
  padding: 14px 12px;
}

.collection-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 4px 10px;
  border-bottom: 1px solid var(--border-color);
  margin-bottom: 8px;
}

.collection-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.collection-tools {
  display: flex;
  align-items: center;
  gap: 2px;
}

.collection-tree {
  flex: 1;
  overflow-y: auto;
  background: transparent;
  --el-tree-node-hover-bg-color: #f5f9ff;
}

.collection-tree :deep(.el-tree-node__content) {
  height: 32px;
  border-radius: 4px;
}

.tree-node {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-width: 0;
  padding-right: 4px;
}

.tree-label {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 13px;
  color: var(--text-regular);
}

.tree-label .el-icon {
  color: var(--primary-color);
  flex-shrink: 0;
}

.tree-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.method-tag {
  flex-shrink: 0;
  transform: scale(0.85);
  transform-origin: left center;
}

.tree-more {
  opacity: 0;
  transition: opacity 0.2s;
}

.tree-node:hover .tree-more {
  opacity: 1;
}

.save-btn {
  margin-left: auto;
}

.thread-list {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border-color);
}

.thread-title {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 22px;
}

.thread-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.thread-chip {
  font-size: 12px;
  color: var(--text-regular);
  background: #f4f6f9;
  border-radius: 10px;
  padding: 2px 10px;
  line-height: 18px;
}

.panel {
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  padding: 18px 20px;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 14px;
}

.panel-title .el-icon {
  color: var(--primary-color);
}

.cfg-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.cfg-req-row {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr) 150px;
  gap: 12px;
  align-items: end;
  margin-bottom: 6px;
}

.method-item,
.url-item,
.timeout-item {
  min-width: 0;
}

.cfg-section {
  margin-top: 14px;
}

.section-label {
  font-size: 13px;
  color: var(--text-regular);
  margin-bottom: 8px;
}

.cfg-collapse {
  border-top: none;
  border-bottom: none;
  margin-bottom: 10px;
}

.cfg-collapse :deep(.el-collapse-item__header) {
  font-size: 13px;
  color: var(--text-regular);
  border-bottom: 1px solid var(--border-color);
}

.cfg-collapse :deep(.el-collapse-item__wrap) {
  border-bottom: 1px solid var(--border-color);
}

.sub-label {
  font-size: 12px;
  color: var(--text-secondary);
  margin: 4px 0 8px;
}

.body-input {
  margin-top: 10px;
}

.body-input :deep(textarea) {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
}

.type-cards {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  width: 100%;
}

.type-card {
  border: 1px solid var(--border-color);
  border-radius: var(--radius-base);
  padding: 12px 14px;
  cursor: pointer;
  transition: all 0.2s ease;
  background: #fafbfc;
}

.type-card:hover {
  border-color: #b3d8ff;
  background: #f5f9ff;
}

.type-card.active {
  border-color: var(--primary-color);
  background: #ecf5ff;
  box-shadow: 0 0 0 1px var(--primary-color) inset;
}

.type-card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
}

.type-card.active .type-card-head {
  color: var(--primary-color);
}

.type-card-desc {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 4px;
  padding-left: 26px;
  line-height: 1.5;
}

.cfg-bottom {
  display: flex;
  align-items: flex-start;
  gap: 28px;
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px dashed var(--border-color);
}

.param-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 24px;
  flex: 1;
  min-width: 0;
}

.param-row :deep(.el-input-number) {
  width: 180px;
}

.cfg-actions {
  flex: 0 0 240px;
}

.start-btn {
  width: 100%;
}

.cfg-tip {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.cfg-tip .el-icon {
  color: var(--warning-color);
  margin-top: 2px;
  flex-shrink: 0;
}

.run-panel {
  flex-shrink: 0;
}

.run-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 12px;
}

.run-info {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.run-type {
  flex-shrink: 0;
  padding: 2px 10px;
  font-size: 12px;
  color: var(--primary-color);
  background: #ecf5ff;
  border-radius: 10px;
}

.run-url {
  font-size: 13px;
  color: var(--text-regular);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.run-time {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--text-secondary);
}

.run-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
  margin-top: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.run-meta b {
  color: var(--text-primary);
  font-weight: 600;
}

.run-meta b.ok { color: var(--success-color); }
.run-meta b.err { color: var(--danger-color); }

.run-error {
  margin-top: 10px;
  padding: 8px 12px;
  background: #fef0f0;
  color: var(--danger-color);
  border-radius: var(--radius-small);
  font-size: 12px;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 12px;
  flex-shrink: 0;
}

.metric-card {
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  padding: 14px 16px;
}

.metric-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.metric-value {
  font-size: 22px;
  font-weight: 600;
  margin: 6px 0 4px;
  color: var(--text-primary);
}

.metric-value.blue { color: var(--primary-color); }
.metric-value.green { color: var(--success-color); }
.metric-value.orange { color: var(--warning-color); }
.metric-value.red { color: var(--danger-color); }

.metric-sub {
  font-size: 11px;
  color: var(--text-secondary);
}

.chart-box {
  height: 300px;
  width: 100%;
}

.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  flex-shrink: 0;
  padding-bottom: 4px;
}

.code-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.code-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.code-tag {
  flex: 0 0 46px;
  text-align: center;
  font-size: 12px;
  padding: 1px 0;
  border-radius: 3px;
  color: #fff;
  background: var(--info-color);
}

.code-tag.green { background: var(--success-color); }
.code-tag.blue { background: var(--primary-color); }
.code-tag.orange { background: var(--warning-color); }
.code-tag.red { background: var(--danger-color); }
.code-tag.gray { background: var(--info-color); }

.code-bar {
  flex: 1;
  height: 8px;
  background: #f0f2f5;
  border-radius: 4px;
  overflow: hidden;
}

.code-bar-inner {
  height: 100%;
  border-radius: 4px;
  background: var(--info-color);
  transition: width 0.3s ease;
}

.code-bar-inner.green { background: var(--success-color); }
.code-bar-inner.blue { background: var(--primary-color); }
.code-bar-inner.orange { background: var(--warning-color); }
.code-bar-inner.red { background: var(--danger-color); }
.code-bar-inner.gray { background: var(--info-color); }

.code-count {
  flex: 0 0 56px;
  text-align: right;
  font-size: 12px;
  color: var(--text-regular);
}

.empty-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.empty-desc {
  font-size: 14px;
  color: var(--text-regular);
  line-height: 1.8;
}

.empty-sub {
  font-size: 12px;
  color: var(--text-secondary);
}

.empty-guide {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  max-width: 760px;
  margin: 8px auto 24px;
  width: 100%;
}

.guide-item {
  display: flex;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-base);
  background: #fafbfc;
}

.guide-item .el-icon {
  color: var(--primary-color);
  margin-top: 2px;
}

.guide-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.guide-desc {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

@media (max-width: 1400px) {
  .metrics-grid {
    grid-template-columns: repeat(3, 1fr);
  }
}

@media (max-width: 1100px) {
  .top-layout {
    grid-template-columns: 1fr;
  }
  .collection-panel {
    max-height: 320px;
  }
  .cfg-req-row {
    grid-template-columns: 110px minmax(0, 1fr);
  }
  .timeout-item {
    grid-column: 1 / -1;
  }
  .type-cards {
    grid-template-columns: 1fr;
  }
  .cfg-bottom {
    flex-direction: column;
  }
  .cfg-actions {
    flex: none;
    width: 100%;
  }
  .detail-grid,
  .empty-guide {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 700px) {
  .metrics-grid {
    grid-template-columns: repeat(2, 1fr);
  }
  .cfg-req-row {
    grid-template-columns: 1fr;
  }
}
</style>
