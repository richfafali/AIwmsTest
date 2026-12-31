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
            <el-select
              v-model="tab.form.env_config_id"
              placeholder="选择环境"
              clearable
              class="env-sel-top"
              @change="loadEnvVarNames"
            >
              <el-option v-for="e in envs" :key="e.id" :label="e.name" :value="e.id" />
            </el-select>
            <el-popover placement="bottom-end" :width="340" trigger="click">
              <template #reference>
                <el-button size="small" :icon="MagicStick">可用变量</el-button>
              </template>
              <div class="var-panel">
                <div class="var-group-title">环境变量</div>
                <div class="var-chips">
                  <el-tag
                    v-for="k in envVarNames"
                    :key="'env-' + k"
                    size="small"
                    class="var-chip"
                    @click="copyVar(k)"
                  >{{ fmtVar(k) }}</el-tag>
                  <span v-if="!envVarNames.length" class="var-empty">未选择环境或环境无变量</span>
                </div>
                <div class="var-group-title">临时变量</div>
                <div class="var-chips">
                  <el-tag
                    v-for="v in tab.form.temp_variables.filter(x => x.name)"
                    :key="'tmp-' + v.name"
                    size="small"
                    type="warning"
                    class="var-chip"
                    @click="copyVar(v.name)"
                  >{{ fmtVar(v.name) }}</el-tag>
                  <span v-if="!tab.form.temp_variables.some(x => x.name)" class="var-empty">暂无临时变量</span>
                </div>
                <div class="var-group-title">CSV 变量</div>
                <div class="var-chips">
                  <el-tag
                    v-for="h in tab.csv.headers"
                    :key="'csv-' + h"
                    size="small"
                    type="success"
                    class="var-chip"
                    @click="copyVar(h)"
                  >{{ fmtVar(h) }}</el-tag>
                  <span v-if="!tab.csv.headers.length" class="var-empty">未上传参数文件</span>
                </div>
                <div class="var-panel-tip">点击变量名复制；输入 <span v-text="'{{'"></span> 会自动提示可用变量</div>
              </div>
            </el-popover>
            <el-button size="small" :icon="View" @click="openPreview">变量预览</el-button>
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
            <div class="url-wrap" @keyup="onVarKeyup" @click="onVarClick">
              <el-input
                v-model="tab.form.url"
                class="url-input"
                placeholder="请求路径，如 {{host}}/api/order/create（支持完整 URL）"
                @keyup.enter="handleSend"
                @blur="hideVarHint"
              />
            </div>
            <el-button
              v-if="!tab.batchRunning"
              type="primary"
              class="send-btn"
              :loading="sending"
              @click="handleSend"
            >{{ sendLabel }}</el-button>
            <el-button
              v-else
              type="danger"
              class="send-btn"
              :icon="VideoPause"
              @click="stopBatch"
            >停止</el-button>
          </div>
          <div class="req-base">
            Base URL：{{ currentBase || '未选择环境' }}
            <el-tag
              v-if="tab.csv.fileName"
              size="small"
              type="success"
              effect="plain"
              class="csv-badge"
            >CSV：{{ tab.csv.fileName }}（{{ tab.csv.rows.length }} 行{{ tab.csv.truncated ? '，已裁剪' : '' }}）</el-tag>
            <el-tag
              v-else-if="tab.form.csv_enabled"
              size="small"
              type="info"
              effect="plain"
              class="csv-badge"
            >该接口启用 CSV 参数化，请重新上传参数文件</el-tag>
          </div>

          <el-tabs v-model="reqTab" class="req-tabs-pane">
            <el-tab-pane name="params">
              <template #label>Params<span v-if="tab.form.params.length" class="tab-count"> {{ tab.form.params.length }}</span></template>
              <KeyValueEditor v-model="tab.form.params" @value-keyup="onVarKeyup" @value-blur="hideVarHint" />
            </el-tab-pane>
            <el-tab-pane name="headers">
              <template #label>Headers<span v-if="tab.form.headers.length" class="tab-count"> {{ tab.form.headers.length }}</span></template>
              <KeyValueEditor v-model="tab.form.headers" @value-keyup="onVarKeyup" @value-blur="hideVarHint" />
            </el-tab-pane>
            <el-tab-pane name="body">
              <template #label>Body</template>
              <el-radio-group v-model="tab.form.body_type" size="small" class="body-type-group">
                <el-radio-button v-for="b in bodyTypes" :key="b.value" :label="b.value">{{ b.label }}</el-radio-button>
              </el-radio-group>

              <div v-if="tab.form.body_type === 'json' || tab.form.body_type === 'raw'" @keyup="onVarKeyup" @click="onVarClick">
                <el-input
                  v-model="tab.form.body"
                  type="textarea"
                  :rows="9"
                  :placeholder="tab.form.body_type === 'json' ? '{\n  &quot;key&quot;: &quot;{{变量名}}&quot;\n}' : '原始请求体内容'"
                  class="body-textarea"
                  @blur="hideVarHint"
                />
              </div>
              <template v-else-if="tab.form.body_type === 'form' || tab.form.body_type === 'x-www-form'">
                <div class="kv-head">
                  <span class="kv-h-key">Key</span>
                  <span class="kv-h-value">Value</span>
                </div>
                <KeyValueEditor v-model="tab.form.form_data" @value-keyup="onVarKeyup" @value-blur="hideVarHint" />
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
            <el-tab-pane name="tempvars">
              <template #label>临时变量<span v-if="tab.form.temp_variables.length" class="tab-count"> {{ tab.form.temp_variables.length }}</span></template>
              <div class="tempvar-toolbar">
                <el-button :icon="Plus" size="small" @click="addTempVar">添加一行</el-button>
                <el-button :icon="Upload" size="small" @click="triggerImportTempVars">导入 JSON</el-button>
                <el-button :icon="Download" size="small" @click="exportTempVars">导出 JSON</el-button>
                <el-button :icon="Delete" size="small" type="danger" plain @click="clearTempVars">清空</el-button>
                <span class="var-tip">仅当前标签页有效，关闭后销毁；可在 URL / Params / Headers / Body / 断言 / 提取规则中使用 <span v-text="'{{变量名}}'"></span></span>
              </div>
              <el-table
                :data="tab.form.temp_variables"
                border
                size="small"
                empty-text="暂无临时变量"
                class="tempvar-table"
              >
                <el-table-column label="变量名" width="240">
                  <template #default="{ row }">
                    <el-input v-model="row.name" size="small" placeholder="变量名，如 orderNo" />
                  </template>
                </el-table-column>
                <el-table-column label="变量值" min-width="240">
                  <template #default="{ row }">
                    <el-input v-model="row.value" size="small" placeholder="变量值" />
                  </template>
                </el-table-column>
                <el-table-column label="备注" min-width="160">
                  <template #default="{ row }">
                    <el-input v-model="row.remark" size="small" placeholder="备注（可选）" />
                  </template>
                </el-table-column>
                <el-table-column label="操作" width="150" align="center">
                  <template #default="{ $index, row }">
                    <el-button link type="primary" size="small" :disabled="!row.name" @click="copyVar(row.name)">复制</el-button>
                    <el-button link type="danger" size="small" @click="removeTempVar($index)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
              <input ref="tempVarInputRef" type="file" accept=".json,application/json" class="hidden-input" @change="onTempVarFileChange" />
            </el-tab-pane>
            <el-tab-pane name="csv">
              <template #label>参数文件 (CSV)<span v-if="tab.csv.rows.length" class="tab-count"> {{ tab.csv.rows.length }}</span></template>
              <div class="csv-toolbar">
                <el-button :icon="Upload" size="small" type="primary" plain @click="triggerCsvUpload">上传 CSV</el-button>
                <el-button :icon="Refresh" size="small" :disabled="!tab.csv.rawText" @click="reparseCsv">刷新预览</el-button>
                <el-button :icon="Delete" size="small" type="danger" plain :disabled="!tab.csv.fileName" @click="removeCsv">移除文件</el-button>
                <el-button :icon="Download" size="small" @click="downloadCsvTemplate">下载模板</el-button>
                <span v-if="tab.csv.fileName" class="csv-file">{{ tab.csv.fileName }}</span>
              </div>
              <el-alert v-if="tab.csv.error" :title="tab.csv.error" type="error" show-icon :closable="false" class="csv-alert" />
              <el-alert
                v-if="tab.csv.truncated"
                :title="`CSV 共 ${tab.csv.totalRows} 行，已按上限裁剪为前 ${tab.csv.rows.length} 行`"
                type="warning"
                show-icon
                :closable="false"
                class="csv-alert"
              />
              <template v-if="tab.csv.headers.length">
                <div class="csv-controls">
                  <span class="csv-label">调试数据行</span>
                  <el-select v-model="tab.csv.selected" size="small" class="csv-row-select">
                    <el-option
                      v-for="(r, i) in tab.csv.rows"
                      :key="i"
                      :label="csvRowLabel(r, i)"
                      :value="i"
                    />
                  </el-select>
                  <el-checkbox v-model="tab.csv.batch" :disabled="tab.batchRunning">批量执行</el-checkbox>
                  <template v-if="tab.csv.batch">
                    <span class="csv-label">请求间隔</span>
                    <el-input-number
                      v-model="tab.csv.interval"
                      :min="0"
                      :max="10000"
                      :step="100"
                      size="small"
                      controls-position="right"
                      class="csv-interval"
                    />
                    <span class="csv-label">ms</span>
                  </template>
                </div>
                <el-table
                  :data="tab.csv.rows"
                  border
                  size="small"
                  max-height="300"
                  class="csv-preview"
                  :row-class-name="csvRowClass"
                  @row-click="onCsvRowClick"
                >
                  <el-table-column label="#" type="index" width="55" align="center" />
                  <el-table-column v-for="h in tab.csv.headers" :key="h" :label="h" min-width="140">
                    <template #default="{ row }">{{ row[h] }}</template>
                  </el-table-column>
                </el-table>
                <div class="csv-hint">
                  变量优先级：CSV 文件变量 &gt; 临时变量 &gt; 环境变量；首行为表头，每行是一组参数，最多 50 行。
                </div>
              </template>
              <el-empty v-else description="上传 CSV 文件后在此预览（首行为表头，每行一组参数）" :image-size="70" />
              <input ref="csvInputRef" type="file" accept=".csv,text/csv" class="hidden-input" @change="onCsvFileChange" />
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
                <template #label>测试结果<span v-if="tab.batchResults.length || tab.assertResults.length" class="tab-count"> {{ tab.batchResults.length || tab.assertResults.length }}</span></template>
              </el-tab-pane>
            </el-tabs>
            <div class="resp-meta">
              <el-tag v-if="tab.batchRunning" type="warning" size="small" effect="dark">
                批量执行中 {{ tab.batchResults.length }}/{{ tab.csv.rows.length }}
              </el-tag>
              <template v-else-if="tab.batchResults.length">
                <el-tag type="success" size="small">通过 {{ batchPassCount }}</el-tag>
                <el-tag type="danger" size="small">失败 {{ tab.batchResults.length - batchPassCount }}</el-tag>
              </template>
              <template v-else-if="tab.resp">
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
            <el-empty v-if="!tab.resp && !tab.batchResults.length && !tab.batchRunning" description="发送请求后在此查看响应" :image-size="70" />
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
                <div v-for="(v, k) in ((tab.resp && tab.resp.headers) || {})" :key="k" class="header-line">
                  <span class="header-k">{{ k }}</span>
                  <span class="header-v">{{ v }}</span>
                </div>
                <el-empty v-if="!tab.resp || !tab.resp.headers || !Object.keys(tab.resp.headers).length" description="无响应头" :image-size="56" />
              </div>
              <div v-show="respTab === 'result'">
                <template v-if="tab.batchResults.length">
                  <div class="batch-summary">
                    <span>共 {{ tab.batchResults.length }} 条，通过 {{ batchPassCount }}，失败 {{ tab.batchResults.length - batchPassCount }}</span>
                    <div class="batch-summary-btns">
                      <el-button size="small" :icon="Download" @click="exportBatchResults">导出结果 Excel</el-button>
                      <el-button size="small" :icon="Delete" @click="clearBatchResults">清空结果</el-button>
                    </div>
                  </div>
                  <el-table :data="tab.batchResults" border size="small" max-height="360" class="batch-table" :row-class-name="batchRowClass">
                    <el-table-column prop="seq" label="序号" width="60" align="center" />
                    <el-table-column label="参数行" min-width="220" show-overflow-tooltip>
                      <template #default="{ row }">{{ row.rowText }}</template>
                    </el-table-column>
                    <el-table-column prop="status" label="状态码" width="80" align="center" />
                    <el-table-column prop="time_ms" label="耗时(ms)" width="90" align="center" />
                    <el-table-column label="结果" width="80" align="center">
                      <template #default="{ row }">
                        <el-tag :type="row.pass ? 'success' : 'danger'" size="small">
                          {{ row.pass ? '成功' : '失败' }}
                        </el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column label="操作" width="100" align="center">
                      <template #default="{ row }">
                        <el-button link type="primary" size="small" @click="openBatchDetail(row)">查看详情</el-button>
                      </template>
                    </el-table-column>
                  </el-table>
                </template>
                <template v-else>
                  <el-empty v-if="!tab.assertResults.length" description="未配置断言" :image-size="56" />
                  <div v-for="(r, i) in tab.assertResults" :key="i" class="assert-line" :class="r.pass === true ? 'ok' : r.pass === false ? 'fail' : 'skip'">
                    <el-icon><CircleCheck v-if="r.pass === true" /><CircleClose v-else-if="r.pass === false" /><Warning v-else /></el-icon>
                    <span class="assert-type">{{ r.type }}</span>
                    <span class="assert-target">{{ r.target || '-' }}</span>
                    <span class="assert-op">{{ r.operator }}</span>
                    <span class="assert-expected">{{ r.expected }}</span>
                    <span class="assert-actual">实际：{{ r.actual }}</span>
                  </div>
                </template>
              </div>
            </template>
          </div>
        </el-card>
      </section>
    </div>

    <!-- 底部：股票行情监控（可收缩，每秒刷新） -->
    <StockTicker />

    <!-- 变量自动提示 -->
    <div
      v-if="varHint.visible"
      class="var-hint"
      :style="{ top: varHint.top + 'px', left: varHint.left + 'px' }"
    >
      <div
        v-for="name in varHint.items"
        :key="name"
        class="var-hint-item"
        @mousedown.prevent="insertVar(name)"
      >{{ fmtVar(name) }}</div>
    </div>

    <!-- 变量预览 -->
    <el-dialog v-model="previewVisible" title="变量预览（渲染后的请求报文）" width="760px">
      <div v-loading="previewLoading" class="preview-box">
        <template v-if="previewData">
          <div class="preview-line"><span class="preview-k">Method</span><span>{{ previewData.method }}</span></div>
          <div class="preview-line"><span class="preview-k">URL</span><span class="preview-url">{{ previewData.url }}</span></div>
          <div class="preview-sub">Headers</div>
          <pre class="preview-pre">{{ pretty(previewData.headers) }}</pre>
          <div class="preview-sub">Params</div>
          <pre class="preview-pre">{{ pretty(previewData.params) }}</pre>
          <template v-if="previewData.form_data && Object.keys(previewData.form_data).length">
            <div class="preview-sub">Form Data</div>
            <pre class="preview-pre">{{ pretty(previewData.form_data) }}</pre>
          </template>
          <template v-if="previewData.body">
            <div class="preview-sub">Body（{{ previewData.body_type }}）</div>
            <pre class="preview-pre">{{ prettyBody(previewData.body) }}</pre>
          </template>
        </template>
        <el-empty v-else description="暂无预览内容" :image-size="60" />
      </div>
      <template #footer>
        <el-button @click="previewVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 批量执行详情 -->
    <el-dialog v-model="batchDetailVisible" title="执行详情" width="780px">
      <template v-if="batchDetail">
        <div class="detail-line">
          <el-tag :type="batchDetail.pass ? 'success' : 'danger'" size="small">
            {{ batchDetail.pass ? '成功' : '失败' }}
          </el-tag>
          <span class="detail-row-text">{{ batchDetail.rowText }}</span>
        </div>
        <div class="detail-title">请求报文</div>
        <pre class="detail-pre">{{ batchDetail.reqText }}</pre>
        <div class="detail-title">响应报文</div>
        <pre class="detail-pre">{{ batchDetail.respText }}</pre>
        <template v-if="batchDetail.asserts && batchDetail.asserts.length">
          <div class="detail-title">断言结果</div>
          <div
            v-for="(a, i) in batchDetail.asserts"
            :key="i"
            class="assert-line"
            :class="a.pass === true ? 'ok' : a.pass === false ? 'fail' : 'skip'"
          >
            <el-icon><CircleCheck v-if="a.pass === true" /><CircleClose v-else-if="a.pass === false" /><Warning v-else /></el-icon>
            <span class="assert-type">{{ a.type }}</span>
            <span class="assert-target">{{ a.target || '-' }}</span>
            <span class="assert-op">{{ a.operator }}</span>
            <span class="assert-expected">{{ a.expected }}</span>
            <span class="assert-actual">实际：{{ a.actual }}</span>
          </div>
        </template>
      </template>
    </el-dialog>

    <!-- 调试历史 -->
    <el-drawer v-model="historyVisible" title="调试历史" size="680px">
      <el-table :data="historyList" v-loading="historyLoading" border style="width: 100%" @row-click="applyHistory">
        <el-table-column prop="method" label="方法" width="80" align="center" />
        <el-table-column prop="url" label="URL" min-width="200" show-overflow-tooltip />
        <el-table-column prop="body_type" label="Body" width="90" align="center" />
        <el-table-column prop="resp_status" label="状态码" width="80" align="center" />
        <el-table-column prop="resp_time_ms" label="耗时(ms)" width="90" align="center" />
        <el-table-column label="变量快照" width="90" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.variables_snapshot" size="small" type="info" effect="plain">已记录</el-tag>
            <span v-else class="resp-meta-text">-</span>
          </template>
        </el-table-column>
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
import { ref, reactive, computed, onMounted, nextTick, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Collection, Delete, Clock, Plus, Upload, Close, CopyDocument, FolderAdd,
  CircleCheck, CircleClose, Warning, MagicStick, View, Download, Refresh, VideoPause,
} from '@element-plus/icons-vue'
import CollectionTree from '../../components/automation/CollectionTree.vue'
import KeyValueEditor from '../../components/automation/KeyValueEditor.vue'
import AssertionEditor from '../../components/automation/AssertionEditor.vue'
import StockTicker from '../../components/automation/StockTicker.vue'
import { apiDebugApi } from '../../api/apiDebug'
import { envConfigApi } from '../../api/envConfig'
import { SCENARIO_SYSTEMS } from '../../constants/scenario'
import {
  parseCsvText, readTextFile, downloadText, buildCsvTemplate, buildBatchResultXls, CSV_MAX_ROWS,
} from '../../utils/debugCsv'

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
const envVarNames = ref([])
const csvInputRef = ref(null)
const tempVarInputRef = ref(null)
const previewVisible = ref(false)
const previewLoading = ref(false)
const previewData = ref(null)
const batchDetailVisible = ref(false)
const batchDetail = ref(null)
const varHint = reactive({
  visible: false, items: [], top: 0, left: 0, target: null, start: 0, end: 0,
})
const VAR_RE = /\{\{\s*([^{}]+?)\s*\}\}/g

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
  temp_variables: [],
  csv_enabled: 0,
  system_name: '',
})

const defaultCsv = () => ({
  fileName: '',
  rawText: '',
  headers: [],
  rows: [],
  selected: 0,
  batch: false,
  interval: 500,
  error: '',
  truncated: false,
  totalRows: 0,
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
  csv: defaultCsv(),
  batchResults: [],
  batchRunning: false,
  batchStop: false,
})

const tabs = ref([makeTab()])
const activeIdx = ref(0)
// 兜底对象，避免极端情况下模板读取报错
const defaults = makeTab('New Request')
const tab = computed(() => tabs.value[activeIdx.value] || defaults)

// ===== 变量体系：环境变量 < 临时变量 < CSV =====
const loadEnvVarNames = async () => {
  try {
    const res = await apiDebugApi.varNames(tab.value.form.env_config_id || undefined)
    envVarNames.value = (res.data && res.data.keys) || []
  } catch (e) {
    envVarNames.value = []
  }
}

const availableVarNames = computed(() => {
  const set = new Set(envVarNames.value)
  ;(tab.value.form.temp_variables || []).forEach((v) => {
    if (v.name && v.name.trim()) set.add(v.name.trim())
  })
  ;(tab.value.csv.headers || []).forEach((h) => set.add(h))
  return Array.from(set)
})

const sendLabel = computed(() => (tab.value.csv.batch && tab.value.csv.rows.length ? '批量发送' : '发送'))
const batchPassCount = computed(() => tab.value.batchResults.filter((r) => r.pass).length)
const batchRowClass = ({ row }) => (row.pass ? '' : 'batch-row-fail')

const deepCopy = (obj) => JSON.parse(JSON.stringify(obj ?? null))
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

/** 本地变量上下文（环境变量值由后端渲染，这里只用于断言期望值/预览辅助） */
const buildLocalCtx = (row) => {
  const ctx = {}
  ;(tab.value.form.temp_variables || []).forEach((v) => {
    if (v.name && v.name.trim()) ctx[v.name.trim()] = v.value ?? ''
  })
  if (row) Object.entries(row).forEach(([k, v]) => { ctx[k] = v })
  return ctx
}

/** 发送给后端的变量（临时变量 + CSV 行，CSV 覆盖临时变量；环境变量由后端读取） */
const requestVariables = (row) => {
  const vars = {}
  ;(tab.value.form.temp_variables || []).forEach((v) => {
    if (v.name && v.name.trim()) vars[v.name.trim()] = v.value ?? ''
  })
  if (row) Object.entries(row).forEach(([k, v]) => { vars[k] = v })
  return vars
}

const renderLocal = (text, ctx) => {
  if (typeof text !== 'string' || !text) return text
  return text.replace(/\{\{\s*([^{}]+?)\s*\}\}/g, (m, key) => {
    const k = key.trim()
    return ctx[k] !== undefined && ctx[k] !== null ? String(ctx[k]) : m
  })
}

const collectRawTexts = () => {
  const f = tab.value.form
  const texts = [f.url, f.body]
  ;['params', 'headers', 'form_data'].forEach((key) => {
    (f[key] || []).forEach((r) => {
      if (r && r.enabled !== false) texts.push(r.value)
    })
  })
  ;(f.assert_rules || []).forEach((r) => {
    if (!r) return
    texts.push(r.target)
    texts.push(r.expected)
  })
  ;(f.extract_rules || []).forEach((r) => { if (r) texts.push(r.path) })
  return texts.filter((t) => typeof t === 'string' && t)
}

const findMissingVars = () => {
  const defined = new Set(availableVarNames.value)
  const missing = new Set()
  collectRawTexts().forEach((text) => {
    const re = new RegExp(VAR_RE.source, 'g')
    let m = re.exec(text)
    while (m) {
      const key = m[1].trim()
      if (key && !defined.has(key)) missing.add(key)
      m = re.exec(text)
    }
  })
  return Array.from(missing)
}

/** 发送前变量校验：存在未定义变量时由用户决定继续或取消 */
const checkMissingVars = async () => {
  const missing = findMissingVars()
  if (!missing.length) return true
  try {
    await ElMessageBox.confirm(
      `未找到变量：${missing.join('、')}。继续发送将原样传递 {{xxx}} 给后端。`,
      '变量未找到',
      { confirmButtonText: '继续发送', cancelButtonText: '取消发送', type: 'warning' },
    )
    return true
  } catch (e) {
    return false
  }
}

const fmtVar = (name) => `{{${name}}}`

const copyVar = async (name) => {
  try {
    await navigator.clipboard.writeText(`{{${name}}}`)
    ElMessage.success(`已复制 {{${name}}}`)
  } catch (e) {
    ElMessage.error('复制失败')
  }
}

// ===== 输入 {{ 自动提示 =====
const showVarHint = (el) => {
  if (!el || !el.value || (el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA')) {
    varHint.visible = false
    return
  }
  const pos = el.selectionStart ?? el.value.length
  const before = el.value.slice(0, pos)
  const m = before.match(/\{\{([^}\s{]*)$/)
  if (!m) {
    varHint.visible = false
    return
  }
  const q = m[1].toLowerCase()
  const items = availableVarNames.value
    .filter((k) => k.toLowerCase().includes(q))
    .slice(0, 12)
  if (!items.length) {
    varHint.visible = false
    return
  }
  const rect = el.getBoundingClientRect()
  varHint.items = items
  varHint.top = rect.bottom + 4
  varHint.left = rect.left
  varHint.target = el
  varHint.start = pos - m[0].length
  varHint.end = pos
  varHint.visible = true
}

const onVarKeyup = (e) => showVarHint(e.target)
const onVarClick = (e) => showVarHint(e.target)
const hideVarHint = () => {
  setTimeout(() => { varHint.visible = false }, 150)
}

const insertVar = (name) => {
  const el = varHint.target
  if (!el) return
  const value = el.value || ''
  el.value = value.slice(0, varHint.start) + `{{${name}}}` + value.slice(varHint.end)
  el.dispatchEvent(new Event('input', { bubbles: true }))
  varHint.visible = false
  const caret = varHint.start + name.length + 4
  nextTick(() => {
    el.focus()
    try { el.setSelectionRange(caret, caret) } catch (e) { /* ignore */ }
  })
}

// ===== 临时变量 =====
const addTempVar = () => tab.value.form.temp_variables.push({ name: '', value: '', remark: '' })
const removeTempVar = (idx) => tab.value.form.temp_variables.splice(idx, 1)

const clearTempVars = async () => {
  if (!tab.value.form.temp_variables.length) return
  try {
    await ElMessageBox.confirm('确定清空当前标签页的全部临时变量？', '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  tab.value.form.temp_variables = []
}

const exportTempVars = () => {
  const rows = (tab.value.form.temp_variables || []).filter((v) => v.name)
  if (!rows.length) {
    ElMessage.warning('暂无临时变量可导出')
    return
  }
  downloadText(
    `临时变量_${Date.now()}.json`,
    JSON.stringify(rows, null, 2),
    'application/json;charset=utf-8',
  )
}

const triggerImportTempVars = () => tempVarInputRef.value && tempVarInputRef.value.click()

const onTempVarFileChange = async (e) => {
  const file = e.target.files && e.target.files[0]
  e.target.value = ''
  if (!file) return
  try {
    const text = await readTextFile(file)
    const data = JSON.parse(text)
    const list = Array.isArray(data)
      ? data
      : Object.entries(data || {}).map(([name, value]) => ({ name, value }))
    const rows = list
      .filter((x) => x && (x.name || x.key))
      .map((x) => ({
        name: String(x.name ?? x.key ?? '').trim(),
        value: x.value === undefined || x.value === null ? '' : String(x.value),
        remark: x.remark || '',
      }))
      .filter((x) => x.name)
    if (!rows.length) {
      ElMessage.error('JSON 中没有可导入的变量')
      return
    }
    rows.forEach((r) => {
      const hit = tab.value.form.temp_variables.find((v) => v.name === r.name)
      if (hit) {
        hit.value = r.value
        hit.remark = r.remark || hit.remark
      } else {
        tab.value.form.temp_variables.push(r)
      }
    })
    ElMessage.success(`已导入 ${rows.length} 个变量`)
  } catch (err) {
    ElMessage.error('JSON 解析失败，请检查文件格式')
  }
}

// ===== CSV 参数文件 =====
const triggerCsvUpload = () => csvInputRef.value && csvInputRef.value.click()

const onCsvFileChange = async (e) => {
  const file = e.target.files && e.target.files[0]
  e.target.value = ''
  if (!file) return
  try {
    const text = await readTextFile(file)
    applyCsvText(text, file.name)
  } catch (err) {
    ElMessage.error('文件读取失败')
  }
}

const applyCsvText = (text, fileName) => {
  const t = tab.value
  t.csv.rawText = text
  t.csv.fileName = fileName || t.csv.fileName || 'data.csv'
  try {
    const parsed = parseCsvText(text, CSV_MAX_ROWS)
    t.csv.headers = parsed.headers
    t.csv.rows = parsed.rows
    t.csv.truncated = parsed.truncated
    t.csv.totalRows = parsed.totalRows
    t.csv.selected = 0
    t.csv.error = ''
    t.form.csv_enabled = 1
    ElMessage.success(`CSV 已解析：${parsed.rows.length} 行数据`)
  } catch (err) {
    t.csv.headers = []
    t.csv.rows = []
    t.csv.truncated = false
    t.csv.totalRows = 0
    t.csv.error = err.message || 'CSV 解析失败'
    t.form.csv_enabled = 0
  }
}

const reparseCsv = () => {
  if (!tab.value.csv.rawText) {
    ElMessage.warning('请先上传 CSV 文件')
    return
  }
  applyCsvText(tab.value.csv.rawText, tab.value.csv.fileName)
}

const removeCsv = () => {
  const t = tab.value
  t.csv = defaultCsv()
  t.form.csv_enabled = 0
  t.batchResults = []
  ElMessage.info('已移除 CSV 文件')
}

const downloadCsvTemplate = () => {
  downloadText('接口调试参数模板.csv', buildCsvTemplate(), 'text/csv;charset=utf-8')
}

const csvRowLabel = (row, i) => {
  const brief = tab.value.csv.headers.map((h) => `${h}=${row[h] ?? ''}`).join(', ')
  return `第${i + 1}行 · ${brief}`.slice(0, 160)
}

const csvRowClass = ({ rowIndex }) => (rowIndex === tab.value.csv.selected ? 'csv-row-active' : '')

const onCsvRowClick = (row) => {
  const idx = tab.value.csv.rows.indexOf(row)
  if (idx >= 0) tab.value.csv.selected = idx
}

// ===== 响应提取 -> 临时变量 =====
const applyExtracted = (resp, row = null) => {
  if (!resp || !resp.json) return
  const ctx = buildLocalCtx(row)
  ;(tab.value.form.extract_rules || []).forEach((r) => {
    if (!r || !r.name || !r.path) return
    const val = getByPath(resp.json, renderLocal(r.path, ctx))
    if (val === undefined || val === null) return
    const text = typeof val === 'object' ? JSON.stringify(val) : String(val)
    const hit = tab.value.form.temp_variables.find((v) => v.name === r.name)
    if (hit) hit.value = text
    else tab.value.form.temp_variables.push({ name: r.name, value: text, remark: '响应提取' })
  })
}

// ===== 变量预览 =====
const openPreview = async () => {
  previewVisible.value = true
  previewLoading.value = true
  previewData.value = null
  try {
    const row = tab.value.csv.headers.length ? tab.value.csv.rows[tab.value.csv.selected] : null
    const res = await apiDebugApi.preview(buildPayload(requestVariables(row), row))
    previewData.value = res.data
  } catch (e) {
    previewData.value = null
  } finally {
    previewLoading.value = false
  }
}

const pretty = (obj) => {
  if (obj === null || obj === undefined) return ''
  try {
    return JSON.stringify(obj, null, 2)
  } catch (e) {
    return String(obj)
  }
}

const prettyBody = (body) => {
  if (typeof body !== 'string') return pretty(body)
  try {
    return JSON.stringify(JSON.parse(body), null, 2)
  } catch (e) {
    return body
  }
}

// ===== 批量执行 =====
const stopBatch = () => {
  tab.value.batchStop = true
  ElMessage.info('正在停止批量执行…')
}

const clearBatchResults = () => {
  tab.value.batchResults = []
}

const buildRequestText = (req) => {
  if (!req) return '（无请求报文）'
  const lines = [`${req.method || ''} ${req.url || ''}`]
  const headers = req.headers || {}
  if (Object.keys(headers).length) {
    lines.push('', 'Headers:')
    Object.entries(headers).forEach(([k, v]) => lines.push(`${k}: ${v}`))
  }
  const params = req.params || {}
  if (Object.keys(params).length) {
    lines.push('', 'Params:')
    Object.entries(params).forEach(([k, v]) => lines.push(`${k}=${v}`))
  }
  const formData = req.form_data || {}
  if (Object.keys(formData).length) {
    lines.push('', 'Form Data:')
    Object.entries(formData).forEach(([k, v]) => lines.push(`${k}=${v}`))
  }
  if (req.body) {
    lines.push('', 'Body:', prettyBody(req.body))
  }
  return lines.join('\n')
}

const buildResponseText = (resp, error) => {
  if (error) return `请求失败：${error}`
  if (!resp) return '（无响应报文）'
  const lines = [`HTTP ${resp.status ?? ''}`]
  if (resp.error) lines.push(`错误：${resp.error}`)
  if (resp.text) lines.push('', resp.text)
  return lines.join('\n')
}

const openBatchDetail = (row) => {
  batchDetail.value = {
    pass: row.pass,
    rowText: row.rowText,
    reqText: buildRequestText(row.request),
    respText: buildResponseText(row.response, row.error),
    asserts: row.asserts || [],
  }
  batchDetailVisible.value = true
}

const exportBatchResults = () => {
  if (!tab.value.batchResults.length) {
    ElMessage.warning('暂无执行结果')
    return
  }
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '')
  downloadText(
    `接口调试结果_${stamp}.xls`,
    buildBatchResultXls(tab.value.batchResults),
    'application/vnd.ms-excel;charset=utf-8',
  )
}

watch(() => tab.value.form.env_config_id, () => loadEnvVarNames())
watch(activeIdx, () => loadEnvVarNames())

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
    loadEnvVarNames()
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
      temp_variables: r.temp_variables || [],
      csv_enabled: r.csv_enabled || 0,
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

const evalAssertions = (rules, resp, ctx = {}) => (rules || [])
  .filter((r) => r.enabled !== false)
  .map((r) => {
    let actual = null
    let pass = null
    const expected = renderLocal(String(r.expected ?? ''), ctx)
    if (r.type === 'status') { actual = resp.status; pass = cmp(actual, r.operator, expected) }
    else if (r.type === 'time') { actual = resp.time_ms; pass = cmp(actual, r.operator, expected) }
    else if (r.type === 'text') { actual = resp.text; pass = cmp(actual, r.operator, expected) }
    else if (r.type === 'json') { actual = getByPath(resp.json, renderLocal(r.target, ctx)); pass = cmp(actual, r.operator, expected) }
    // script 类型一期不执行，pass 保持 null
    return {
      ...r,
      expected,
      actual: actual !== null && typeof actual === 'object' ? JSON.stringify(actual) : actual,
      pass,
    }
  })

// ===== 发送 =====
const buildPayload = (vars = {}, row = null) => ({
  method: tab.value.form.method,
  url: tab.value.form.url,
  headers: tab.value.form.headers,
  params: tab.value.form.params,
  body_type: tab.value.form.body_type,
  body: tab.value.form.body,
  form_data: tab.value.form.form_data,
  env_config_id: tab.value.form.env_config_id,
  file_field: tab.value.form.file_field,
  variables: vars,
  variables_snapshot: {
    env_config_id: tab.value.form.env_config_id,
    temp_variables: deepCopy(tab.value.form.temp_variables || []),
    csv: tab.value.csv.fileName
      ? {
        fileName: tab.value.csv.fileName,
        headers: deepCopy(tab.value.csv.headers),
        selected: tab.value.csv.selected,
        row: row ? deepCopy(row) : null,
      }
      : null,
  },
})

const runOneRequest = async (payload) => {
  const files = tab.value.fileList.map((f) => f.raw).filter(Boolean)
  return files.length
    ? apiDebugApi.sendUpload(payload, files)
    : apiDebugApi.send(payload)
}

const sendOne = async () => {
  sending.value = true
  try {
    const row = tab.value.csv.headers.length ? tab.value.csv.rows[tab.value.csv.selected] : null
    const res = await runOneRequest(buildPayload(requestVariables(row), row))
    tab.value.resp = res.data.response
    tab.value.historyId = res.data.history_id
    tab.value.batchResults = []
    tab.value.assertResults = evalAssertions(
      tab.value.form.assert_rules,
      res.data.response,
      buildLocalCtx(row),
    )
    applyExtracted(res.data.response, row)
    respTab.value = 'body'
  } finally {
    sending.value = false
  }
}

const runBatch = async () => {
  const rows = tab.value.csv.rows
  if (!rows.length) {
    ElMessage.warning('请先上传 CSV 参数文件')
    return
  }
  tab.value.batchResults = []
  tab.value.assertResults = []
  tab.value.batchRunning = true
  tab.value.batchStop = false
  respTab.value = 'result'
  try {
    for (let i = 0; i < rows.length; i++) {
      if (tab.value.batchStop) break
      const row = rows[i]
      let response = null
      let request = null
      let error = ''
      try {
        const res = await runOneRequest(buildPayload(requestVariables(row), row))
        response = res.data.response
        request = res.data.request
      } catch (e) {
        error = (e && e.response && e.response.data && e.response.data.detail) || (e && e.message) || '请求失败'
      }
      const asserts = response
        ? evalAssertions(tab.value.form.assert_rules || [], response, buildLocalCtx(row))
        : []
      const allAssertPass = asserts.every((a) => a.pass !== false)
      const pass = !!response && !response.error && !error
        && response.status != null && response.status < 400 && allAssertPass
      const rowText = Object.entries(row).map(([k, v]) => `${k}=${v}`).join(', ')
      let respSummary = ''
      if (response) respSummary = String(response.text || '').replace(/\s+/g, ' ').slice(0, 120)
      tab.value.batchResults.push({
        seq: i + 1,
        row,
        rowText,
        status: response ? response.status : null,
        time_ms: response ? response.time_ms : 0,
        pass,
        error: error || (response && response.error) || '',
        request,
        response,
        asserts,
        respSummary,
      })
      if (response) applyExtracted(response, row)
      if (i < rows.length - 1 && !tab.value.batchStop && tab.value.csv.interval > 0) {
        await sleep(tab.value.csv.interval)
      }
    }
  } finally {
    tab.value.batchRunning = false
  }
  if (tab.value.batchStop) ElMessage.info('批量执行已停止')
  else ElMessage.success(`批量执行完成，共 ${tab.value.batchResults.length} 条`)
}

const handleSend = async () => {
  if (!tab.value.form.url) {
    ElMessage.warning('请输入请求 URL')
    return
  }
  if (tab.value.batchRunning) return
  const canSend = await checkMissingVars()
  if (!canSend) return
  if (tab.value.csv.batch && tab.value.csv.rows.length) {
    await runBatch()
    return
  }
  await sendOne()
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
  const snap = row.variables_snapshot
  if (snap) {
    if (Array.isArray(snap.temp_variables)) {
      t.form.temp_variables = snap.temp_variables.map((v) => ({
        name: v.name || '',
        value: v.value ?? '',
        remark: v.remark || '',
      }))
    }
    if (snap.csv && snap.csv.selected != null && t.csv.rows.length) {
      t.csv.selected = Math.min(snap.csv.selected, t.csv.rows.length - 1)
    }
  }
  historyVisible.value = false
  ElMessage.success(snap ? '已回填请求与变量快照' : '已回填到当前请求')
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
  temp_variables: tab.value.form.temp_variables,
  csv_enabled: tab.value.form.csv_enabled ? 1 : 0,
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
  loadEnvVarNames()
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

/* ===== 变量 / CSV 参数化 ===== */
.url-wrap {
  flex: 1;
  min-width: 200px;
}
.url-wrap .url-input {
  width: 100%;
}
.var-panel {
  font-size: 12px;
}
.var-group-title {
  font-weight: 600;
  color: var(--text-primary);
  margin: 8px 0 6px;
}
.var-group-title:first-child {
  margin-top: 0;
}
.var-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.var-chip {
  cursor: pointer;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.var-empty {
  color: var(--text-secondary);
}
.var-panel-tip {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--border-color, #ebeef5);
  color: var(--text-secondary);
}
.var-hint {
  position: fixed;
  z-index: 3000;
  min-width: 180px;
  max-height: 240px;
  overflow-y: auto;
  background: var(--bg-card, #fff);
  border: 1px solid var(--border-color, #e4e7ed);
  border-radius: 6px;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.12);
  padding: 4px;
}
.var-hint-item {
  padding: 6px 10px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 12px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  color: var(--text-regular);
}
.var-hint-item:hover {
  background: var(--primary-light, #ecf5ff);
  color: var(--primary-color);
}
.tab-count {
  color: var(--primary-color);
  font-size: 11px;
}
.csv-badge {
  margin-left: 8px;
}
.hidden-input {
  display: none;
}
.tempvar-toolbar,
.csv-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.var-tip,
.csv-hint {
  font-size: 12px;
  color: var(--text-secondary);
}
.csv-hint {
  margin-top: 8px;
}
.csv-file {
  font-size: 12px;
  color: var(--text-regular);
  font-weight: 600;
}
.csv-alert {
  margin-bottom: 10px;
}
.csv-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.csv-label {
  font-size: 12px;
  color: var(--text-secondary);
}
.csv-row-select {
  width: 360px;
}
.csv-interval {
  width: 120px;
}
.csv-row-active {
  background: var(--primary-light, #ecf5ff) !important;
}
.batch-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--text-regular);
}
.batch-summary-btns {
  display: flex;
  gap: 8px;
}
.batch-row-fail {
  background: rgba(245, 108, 108, 0.08) !important;
}
.preview-box {
  min-height: 120px;
}
.preview-line {
  display: flex;
  gap: 12px;
  padding: 6px 0;
  font-size: 13px;
  border-bottom: 1px dashed var(--border-color, #ebeef5);
}
.preview-k {
  width: 64px;
  flex-shrink: 0;
  color: var(--text-secondary);
}
.preview-url {
  word-break: break-all;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
.preview-sub {
  margin: 12px 0 6px;
  font-weight: 600;
  font-size: 13px;
}
.preview-pre,
.detail-pre {
  margin: 0;
  padding: 10px 12px;
  background: #f7f8fa;
  border-radius: 6px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 260px;
  overflow: auto;
}
.detail-line {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}
.detail-row-text {
  font-size: 12px;
  color: var(--text-regular);
  word-break: break-all;
}
.detail-title {
  margin: 12px 0 6px;
  font-weight: 600;
  font-size: 13px;
}
</style>
