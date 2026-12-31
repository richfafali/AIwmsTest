<template>
  <div class="page-container env-config-page">
    <div class="page-header">
      <h2>环境配置</h2>
      <div>
        <el-button v-if="can('POST', '/api/env-configs')" type="primary" :icon="Plus" @click="openDialog()">新增环境</el-button>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="filter-bar">
      <el-select v-model="filters.category" placeholder="系统类别" clearable style="width: 140px" @change="onFilterChange">
        <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
      </el-select>
      <el-select v-model="filters.env_type" placeholder="环境" clearable style="width: 120px" @change="onFilterChange">
        <el-option label="STG" value="STG" />
        <el-option label="UAT" value="UAT" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 120px" @change="onFilterChange">
        <el-option label="启用" value="启用" />
        <el-option label="禁用" value="禁用" />
      </el-select>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
    </div>

    <!-- 表格 -->
    <el-table :data="tableData" border fit style="width: 100%" v-loading="loading" row-key="id">
      <el-table-column prop="name" label="环境名称" min-width="160" show-overflow-tooltip />
      <el-table-column prop="category" label="类别" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="categoryTag(row.category)" size="small" effect="light">{{ row.category }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="site" label="站点" width="80" align="center">
        <template #default="{ row }">{{ row.site || '—' }}</template>
      </el-table-column>
      <el-table-column prop="system_type" label="系统类型" width="90" align="center">
        <template #default="{ row }">{{ row.system_type || '—' }}</template>
      </el-table-column>
      <el-table-column prop="env_type" label="环境" width="80" align="center">
        <template #default="{ row }">
          <el-tag :type="row.env_type === 'STG' ? 'warning' : 'danger'" size="small">{{ row.env_type }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="接口前置URL" min-width="220">
        <template #default="{ row }">
          <span v-if="row.base_url" class="db-conn">{{ row.base_url }}</span>
          <span v-else class="empty-text">—</span>
        </template>
      </el-table-column>
      <el-table-column label="数据库连接" min-width="240">
        <template #default="{ row }">
          <span class="db-conn">{{ row.db_user }}@{{ row.db_host }}:{{ row.db_port }}/{{ row.db_name }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="80" align="center">
        <template #default="{ row }">
          <el-switch
            :model-value="row.status === '启用'"
            :disabled="!can('PUT', `/api/env-configs/${row.id}`)"
            @change="(val) => toggleStatus(row, val)"
            active-color="#13c2c2"
          />
        </template>
      </el-table-column>
      <el-table-column prop="remark" label="备注" min-width="140" show-overflow-tooltip />
      <el-table-column label="操作" width="300" align="center" fixed="right">
        <template #default="{ row }">
          <div class="op-cell">
            <el-button v-if="can('GET', `/api/env-configs/${row.id}/variables`)" size="small" link type="primary" :icon="Key" @click="openVarDrawer(row)">变量</el-button>
            <el-button v-if="can('GET', `/api/env-configs/${row.id}/db-configs`)" size="small" link type="primary" :icon="Coin" @click="openDbDialog(row)">数据库配置</el-button>
            <el-button v-if="can('PUT', `/api/env-configs/${row.id}`)" size="small" link type="primary" :icon="Edit" @click="openDialog(row)">编辑</el-button>
            <el-dropdown v-if="can('DELETE', `/api/env-configs/${row.id}`)" trigger="hover" @command="(cmd) => handleMoreCommand(cmd, row)">
              <el-button size="small" link type="primary">更多<el-icon class="el-icon--right"><ArrowDown /></el-icon></el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="delete" :icon="Delete">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <PaginationBar
      :page="pagination.page"
      :size="pagination.size"
      :total="pagination.total"
      @update:page="(v) => { pagination.page = v; loadData() }"
      @update:size="(v) => { pagination.size = v; pagination.page = 1; loadData() }"
    />

    <!-- 新增/编辑弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑环境配置' : '新增环境配置'"
      width="720px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="110px" label-position="right">
        <el-form-item label="环境名称" prop="name">
          <el-input v-model="form.name" placeholder="如：东莞 FAWMS(STG)" />
        </el-form-item>
        <el-form-item label="系统类别" prop="category">
          <el-radio-group v-model="form.category" @change="onCategoryChange">
            <el-radio-button label="本系统" />
            <el-radio-button label="WMS" />
            <el-radio-button label="SRM" />
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.category !== '本系统'" label="站点" prop="site">
          <el-radio-group v-model="form.site">
            <el-radio-button label="东莞" />
            <el-radio-button label="苏州" />
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="form.category !== '本系统'" label="系统类型" prop="system_type">
          <el-radio-group v-model="form.system_type">
            <el-radio-button label="FA" />
            <el-radio-button label="型材" />
          </el-radio-group>
        </el-form-item>
        <el-form-item label="环境类型" prop="env_type">
          <el-radio-group v-model="form.env_type">
            <el-radio-button label="STG" />
            <el-radio-button label="UAT" />
          </el-radio-group>
        </el-form-item>
        <el-form-item label="接口URL" prop="base_url">
          <el-input v-model="form.base_url" placeholder="如：http://192.168.1.100:8080/api" />
        </el-form-item>
        <el-divider content-position="left">数据库连接</el-divider>
        <el-form-item label="数据库类型" prop="db_type">
          <el-select v-model="form.db_type" style="width: 100%" @change="onDbTypeChange">
            <el-option label="MySQL" value="mysql" />
            <el-option label="PostgreSQL" value="postgresql" />
            <el-option label="SQL Server" value="sqlserver" />
            <el-option label="Oracle" value="oracle" />
            <el-option label="SQLite" value="sqlite" />
          </el-select>
        </el-form-item>
        <el-form-item label="主机地址" prop="db_host">
          <el-input v-model="form.db_host" placeholder="127.0.0.1" :disabled="form.db_type === 'sqlite'" />
        </el-form-item>
        <el-form-item label="端口" prop="db_port">
          <el-input-number v-model="form.db_port" :min="1" :max="65535" controls-position="right" style="width: 100%" :disabled="form.db_type === 'sqlite'" />
        </el-form-item>
        <el-form-item label="数据库名" prop="db_name">
          <el-input v-model="form.db_name" :placeholder="form.db_type === 'sqlite' ? '数据库文件路径 / 服务名' : 'wms_test_stg'" />
        </el-form-item>
        <el-form-item label="用户名" prop="db_user">
          <el-input v-model="form.db_user" placeholder="请显式填写配置" :disabled="form.db_type === 'sqlite'" />
        </el-form-item>
        <el-form-item label="密码" prop="db_password">
          <el-input v-model="form.db_password" type="password" show-password placeholder="请显式填写配置" :disabled="form.db_type === 'sqlite'" />
        </el-form-item>
        <el-form-item label=" ">
          <el-button v-if="can('POST', '/api/env-configs/test-connection')" :icon="Connection" :loading="testingConn" @click="handleTestConnection">测试连接</el-button>
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-switch v-model="form.status" active-value="启用" inactive-value="禁用" active-color="#13c2c2" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="2" placeholder="可选备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button v-if="can(isEdit ? 'PUT' : 'POST', isEdit ? `/api/env-configs/${form.id}` : '/api/env-configs')" type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- 环境变量抽屉 -->
    <el-drawer
      v-model="varDrawerVisible"
      :title="`${currentEnvRow?.name || ''} - 环境变量`"
      size="880px"
      direction="rtl"
      destroy-on-close
    >
      <div class="var-drawer">
        <div class="var-toolbar">
          <el-select v-model="varFilter.category" placeholder="分组" clearable size="small" style="width: 120px" @change="loadVariables">
            <el-option label="认证" value="auth" />
            <el-option label="接口" value="api" />
            <el-option label="业务" value="business" />
            <el-option label="自定义" value="custom" />
          </el-select>
          <el-button v-if="can('POST', `/api/env-configs/${currentEnvRow?.id}/variables`)" type="primary" size="small" :icon="Plus" @click="openVarDialog()">新增变量</el-button>
        </div>
        <el-table :data="varTableData" border fit v-loading="varLoading" size="small" style="width: 100%">
          <el-table-column prop="var_key" label="变量名" min-width="130" show-overflow-tooltip />
          <el-table-column prop="var_value" label="值" min-width="140" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.var_type === 'secret'" class="var-secret">******</span>
              <span v-else>{{ row.var_value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="var_type" label="类型" width="75" align="center">
            <template #default="{ row }">
              <el-tag size="small" :type="varTypeTag(row.var_type)">{{ row.var_type }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="category" label="分组" width="75" align="center">
            <template #default="{ row }">
              <el-tag size="small" effect="plain" type="info">{{ varCategoryLabel(row.category) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="130" align="center">
            <template #default="{ row }">
              <div class="var-op-cell">
                <el-button v-if="can('PUT', `/api/env-configs/variables/${row.id}`)" size="small" link :icon="Edit" @click="openVarDialog(row)">编辑</el-button>
                <el-button v-if="can('DELETE', `/api/env-configs/variables/${row.id}`)" size="small" link type="danger" :icon="Delete" @click="handleDeleteVar(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 变量新增/编辑弹窗 -->
      <el-dialog
        v-model="varDialogVisible"
        :title="varIsEdit ? '编辑变量' : '新增变量'"
        width="480px"
        append-to-body
        destroy-on-close
      >
        <el-form ref="varFormRef" :model="varForm" :rules="varRules" label-width="80px">
          <el-form-item label="变量名" prop="var_key">
            <el-input v-model="varForm.var_key" placeholder="如 wms_username" />
          </el-form-item>
          <el-form-item label="变量值" prop="var_value">
            <el-input
              v-if="varForm.var_type === 'secret'"
              v-model="varForm.var_value"
              type="password"
              show-password
              :placeholder="varIsEdit ? '留空则不修改' : '请输入密码'"
            />
            <el-input v-else v-model="varForm.var_value" placeholder="变量值" />
          </el-form-item>
          <el-form-item label="类型" prop="var_type">
            <el-radio-group v-model="varForm.var_type">
              <el-radio-button label="string" />
              <el-radio-button label="number" />
              <el-radio-button label="boolean" />
              <el-radio-button label="secret" />
            </el-radio-group>
          </el-form-item>
          <el-form-item label="分组" prop="category">
            <el-select v-model="varForm.category" style="width: 100%">
              <el-option label="认证" value="auth" />
              <el-option label="接口" value="api" />
              <el-option label="业务" value="business" />
              <el-option label="自定义" value="custom" />
            </el-select>
          </el-form-item>
          <el-form-item label="描述">
            <el-input v-model="varForm.description" placeholder="可选描述" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="varDialogVisible = false">取消</el-button>
          <el-button v-if="can(varIsEdit ? 'PUT' : 'POST', varIsEdit ? `/api/env-configs/variables/${varForm.id}` : `/api/env-configs/${currentEnvRow?.id}/variables`)" type="primary" :loading="varSaving" @click="handleSaveVar">保存</el-button>
        </template>
      </el-dialog>
    </el-drawer>

    <!-- 数据库配置弹窗 -->
    <el-dialog
      v-model="dbDialogVisible"
      :title="`${currentDbEnvRow?.name || ''} - 数据库配置`"
      width="1120px"
      destroy-on-close
    >
      <div class="db-dialog">
        <div class="db-toolbar">
          <el-button v-if="can('POST', `/api/env-configs/${currentDbEnvRow?.id}/db-configs`)" type="primary" size="small" :icon="Plus" @click="openDbFormDialog()">新增数据库配置</el-button>
        </div>
        <el-table :data="dbTableData" border fit v-loading="dbLoading" size="small" style="width: 100%">
          <el-table-column prop="name" label="数据库名称" min-width="140" show-overflow-tooltip />
          <el-table-column prop="db_type" label="数据库类型" width="110" align="center">
            <template #default="{ row }">
              <el-tag size="small" effect="plain">{{ dbTypeLabel(row.db_type) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="db_host" label="主机地址" min-width="130" show-overflow-tooltip>
            <template #default="{ row }">{{ row.db_host || '—' }}</template>
          </el-table-column>
          <el-table-column prop="db_port" label="端口" width="80" align="center">
            <template #default="{ row }">{{ row.db_port || '—' }}</template>
          </el-table-column>
          <el-table-column prop="db_name" label="数据库名" min-width="120" show-overflow-tooltip>
            <template #default="{ row }">{{ row.db_name || '—' }}</template>
          </el-table-column>
          <el-table-column prop="db_user" label="用户名" min-width="100" show-overflow-tooltip>
            <template #default="{ row }">{{ row.db_user || '—' }}</template>
          </el-table-column>
          <el-table-column prop="db_password" label="密码" min-width="90" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.db_password" class="db-conn">{{ row.db_password }}</span>
              <span v-else class="empty-text">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="remark" label="备注" min-width="120" show-overflow-tooltip>
            <template #default="{ row }">{{ row.remark || '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="190" align="center" fixed="right">
            <template #default="{ row }">
              <div class="db-op-cell">
                <el-button v-if="can('PUT', `/api/env-configs/db-configs/${row.id}`)" size="small" link type="primary" :icon="Edit" @click="openDbFormDialog(row)">编辑</el-button>
                <el-button v-if="can('POST', '/api/env-configs/db-configs/test-connection')"
                  size="small"
                  link
                  type="primary"
                  :icon="Connection"
                  :loading="testingDbId === row.id"
                  @click="handleTestDbConnection(row)"
                >测试连接</el-button>
                <el-button v-if="can('DELETE', `/api/env-configs/db-configs/${row.id}`)" size="small" link type="danger" :icon="Delete" @click="handleDeleteDbConfig(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 新增/编辑数据库配置 -->
      <el-dialog
        v-model="dbFormVisible"
        :title="dbIsEdit ? '编辑数据库配置' : '新增数据库配置'"
        width="560px"
        append-to-body
        destroy-on-close
      >
        <el-form ref="dbFormRef" :model="dbForm" :rules="dbRules" label-width="100px">
          <el-form-item label="数据库名称" prop="name">
            <el-input v-model="dbForm.name" placeholder="如：东莞型材WMS主库" />
          </el-form-item>
          <el-form-item label="数据库类型" prop="db_type">
            <el-select v-model="dbForm.db_type" style="width: 100%" @change="onDbFormTypeChange">
              <el-option label="MySQL" value="mysql" />
              <el-option label="PostgreSQL" value="postgresql" />
              <el-option label="SQL Server" value="sqlserver" />
              <el-option label="Oracle" value="oracle" />
              <el-option label="SQLite" value="sqlite" />
            </el-select>
          </el-form-item>
          <el-form-item label="主机地址" prop="db_host">
            <el-input v-model="dbForm.db_host" placeholder="127.0.0.1" :disabled="dbForm.db_type === 'sqlite'" />
          </el-form-item>
          <el-form-item label="端口" prop="db_port">
            <el-input-number v-model="dbForm.db_port" :min="0" :max="65535" controls-position="right" style="width: 100%" :disabled="dbForm.db_type === 'sqlite'" />
          </el-form-item>
          <el-form-item label="数据库名" prop="db_name">
            <el-input v-model="dbForm.db_name" :placeholder="dbForm.db_type === 'sqlite' ? '数据库文件路径' : 'wms_test_stg'" />
          </el-form-item>
          <el-form-item label="用户名" prop="db_user">
            <el-input v-model="dbForm.db_user" placeholder="请显式填写配置" :disabled="dbForm.db_type === 'sqlite'" />
          </el-form-item>
          <el-form-item label="密码" prop="db_password">
            <el-input v-model="dbForm.db_password" type="password" show-password placeholder="请显式填写配置" :disabled="dbForm.db_type === 'sqlite'" />
          </el-form-item>
          <el-form-item label=" ">
            <el-button v-if="can('POST', '/api/env-configs/db-configs/test-connection')" :icon="Connection" :loading="dbTesting" @click="handleTestDbForm">测试连接</el-button>
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="dbForm.remark" type="textarea" :rows="2" placeholder="可选备注" />
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="dbFormVisible = false">取消</el-button>
          <el-button v-if="can(dbIsEdit ? 'PUT' : 'POST', dbIsEdit ? `/api/env-configs/db-configs/${dbForm.id}` : `/api/env-configs/${currentDbEnvRow?.id}/db-configs`)" type="primary" :loading="dbSaving" @click="handleSaveDbConfig">保存</el-button>
        </template>
      </el-dialog>
    </el-dialog>
  </div>
</template>

<script setup>
import { useAccess } from '../../security/useAccess'
const can = useAccess()
import { ref, reactive, onMounted } from 'vue'
import { Plus, Edit, Delete, Refresh, Key, ArrowDown, Connection, Coin } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { envConfigApi } from '../../api/envConfig'
import PaginationBar from '../../components/common/PaginationBar.vue'

const loading = ref(false)
const saving = ref(false)
const tableData = ref([])

const categories = ['本系统', 'WMS', 'SRM']

const filters = reactive({
  env_type: '',
  category: '',
  status: '',
})

const pagination = reactive({ page: 1, size: 20, total: 0 })

const dialogVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const testingConn = ref(false)

const defaultForm = () => ({
  name: '',
  category: 'WMS',
  site: '东莞',
  system_type: 'FA',
  env_type: 'STG',
  base_url: '',
  db_type: 'mysql',
  db_host: '127.0.0.1',
  db_port: 3306,
  db_name: '',
  db_user: '',
  db_password: '',
  status: '启用',
  remark: '',
})

const form = reactive(defaultForm())

const rules = {
  name: [{ required: true, message: '请输入环境名称', trigger: 'blur' }],
  category: [{ required: true, message: '请选择系统类别', trigger: 'change' }],
  env_type: [{ required: true, message: '请选择环境类型', trigger: 'change' }],
  db_type: [{ required: true, message: '请选择数据库类型', trigger: 'change' }],
  db_host: [{ required: true, message: '请输入主机地址', trigger: 'blur' }],
  db_name: [{ required: true, message: '请输入数据库名', trigger: 'blur' }],
  db_user: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  db_password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

const countByType = (envType) => allData.value.filter(i => i.env_type === envType).length

const categoryTag = (cat) => {
  if (cat === '本系统') return 'primary'
  if (cat === 'WMS') return 'success'
  if (cat === 'SRM') return 'warning'
  return 'info'
}

const handleMoreCommand = (cmd, row) => {
  if (cmd === 'delete') handleDelete(row)
}

const onCategoryChange = (val) => {
  if (val === '本系统') {
    form.site = ''
    form.system_type = ''
  } else {
    if (!form.site) form.site = '东莞'
    if (!form.system_type) form.system_type = 'FA'
  }
}

// 数据库类型切换：自动调整默认端口
const DB_DEFAULT_PORTS = { mysql: 3306, postgresql: 5432, sqlserver: 1433, oracle: 1521, sqlite: 0 }
const onDbTypeChange = (val) => {
  if (val === 'sqlite') {
    form.db_host = ''
    form.db_port = 0
    form.db_user = ''
    form.db_password = ''
  } else {
    const cur = form.db_port
    if (!cur || cur === 0 || Object.values(DB_DEFAULT_PORTS).includes(cur)) {
      form.db_port = DB_DEFAULT_PORTS[val] || 3306
    }
    if (!form.db_host) form.db_host = '127.0.0.1'
    if (!form.db_user) form.db_user = 'root'
  }
}

// 测试数据库连接
const handleTestConnection = async () => {
  if (form.db_type !== 'sqlite') {
    if (!form.db_host || !form.db_name || !form.db_user) {
      ElMessage.warning('请先填写主机地址、数据库名、用户名')
      return
    }
  } else if (!form.db_name) {
    ElMessage.warning('请先填写数据库文件路径')
    return
  }
  testingConn.value = true
  try {
    const res = await envConfigApi.testConnection({
      db_type: form.db_type,
      db_host: form.db_host,
      db_port: form.db_port,
      db_name: form.db_name,
      db_user: form.db_user,
      db_password: form.db_password,
    })
    if (res.code === 0) {
      ElMessage.success(res.message || '数据库连接成功')
    } else {
      ElMessage.error(res.message || '数据库连接失败')
    }
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    testingConn.value = false
  }
}

const loadData = async () => {
  loading.value = true
  try {
    const params = { page: pagination.page, size: pagination.size }
    if (filters.env_type) params.env_type = filters.env_type
    if (filters.category) params.category = filters.category
    if (filters.status) params.status = filters.status
    const res = await envConfigApi.list(params)
    tableData.value = res.data?.items || []
    pagination.total = res.data?.total || 0
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    loading.value = false
  }
}

const onFilterChange = () => {
  pagination.page = 1
  loadData()
}

const resetFilters = () => {
  filters.env_type = ''
  filters.category = ''
  filters.status = ''
  pagination.page = 1
  loadData()
}

const openDialog = (row) => {
  isEdit.value = !!row
  Object.assign(form, defaultForm())
  if (row) {
    Object.assign(form, row)
  }
  dialogVisible.value = true
}

const handleSave = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      if (isEdit.value) {
        await envConfigApi.update(form.id, form)
        ElMessage.success('更新成功')
      } else {
        await envConfigApi.create(form)
        ElMessage.success('创建成功')
      }
      dialogVisible.value = false
      loadData()
    } catch (e) {
      // 错误已由拦截器处理
    } finally {
      saving.value = false
    }
  })
}

const handleDelete = (row) => {
  ElMessageBox.confirm(`确定删除环境「${row.name}」吗？`, '提示', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  }).then(async () => {
    await envConfigApi.delete(row.id)
    ElMessage.success('删除成功')
    loadData()
  }).catch(() => {})
}

const toggleStatus = async (row, val) => {
  const newStatus = val ? '启用' : '禁用'
  try {
    await envConfigApi.update(row.id, { status: newStatus })
    row.status = newStatus
    ElMessage.success(`${row.name} 已${newStatus}`)
  } catch (e) {
    // 错误已由拦截器处理
  }
}

// ===== 环境变量管理 =====
const varDrawerVisible = ref(false)
const varLoading = ref(false)
const varSaving = ref(false)
const varTableData = ref([])
const currentEnvRow = ref(null)
const varDialogVisible = ref(false)
const varIsEdit = ref(false)
const varFormRef = ref(null)

const varFilter = reactive({ category: '' })

const defaultVarForm = () => ({
  id: null,
  var_key: '',
  var_value: '',
  var_type: 'string',
  category: 'custom',
  description: '',
})

const varForm = reactive(defaultVarForm())

const varRules = {
  var_key: [{ required: true, message: '请输入变量名', trigger: 'blur' }],
  var_value: [{ required: false, message: '请输入变量值', trigger: 'blur' }],
  var_type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  category: [{ required: true, message: '请选择分组', trigger: 'change' }],
}

const varTypeTag = (type) => {
  const map = { string: 'info', number: 'success', boolean: 'warning', secret: 'danger' } // pragma: allowlist secret -- UI tag name, no credential
  return map[type] || 'info'
}

const varCategoryLabel = (cat) => {
  const map = { auth: '认证', api: '接口', business: '业务', custom: '自定义' }
  return map[cat] || cat
}

const openVarDrawer = (row) => {
  currentEnvRow.value = row
  varFilter.category = ''
  varDrawerVisible.value = true
  loadVariables()
}

const loadVariables = async () => {
  if (!currentEnvRow.value) return
  varLoading.value = true
  try {
    const params = { page: 1, size: 500 }
    if (varFilter.category) params.category = varFilter.category
    const res = await envConfigApi.listVariables(currentEnvRow.value.id, params)
    varTableData.value = res.data?.items || []
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    varLoading.value = false
  }
}

const openVarDialog = (row) => {
  varIsEdit.value = !!row
  Object.assign(varForm, defaultVarForm())
  if (row) {
    Object.assign(varForm, {
      id: row.id,
      var_key: row.var_key,
      var_value: row.var_type === 'secret' ? '' : row.var_value,
      var_type: row.var_type,
      category: row.category,
      description: row.description || '',
    })
  }
  varDialogVisible.value = true
}

const handleSaveVar = async () => {
  await varFormRef.value.validate(async (valid) => {
    if (!valid) return
    varSaving.value = true
    try {
      const data = {
        var_key: varForm.var_key,
        var_value: varForm.var_value || '******',
        var_type: varForm.var_type,
        category: varForm.category,
        description: varForm.description,
      }
      if (varIsEdit.value) {
        await envConfigApi.updateVariable(varForm.id, data)
        ElMessage.success('更新成功')
      } else {
        await envConfigApi.createVariable(currentEnvRow.value.id, data)
        ElMessage.success('创建成功')
      }
      varDialogVisible.value = false
      loadVariables()
    } catch (e) {
      // 错误已由拦截器处理
    } finally {
      varSaving.value = false
    }
  })
}

const handleDeleteVar = (row) => {
  ElMessageBox.confirm(`确定删除变量「${row.var_key}」吗？`, '提示', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  }).then(async () => {
    await envConfigApi.deleteVariable(row.id)
    ElMessage.success('删除成功')
    loadVariables()
  }).catch(() => {})
}

// ===== 数据库配置管理 =====
const dbDialogVisible = ref(false)
const dbLoading = ref(false)
const dbSaving = ref(false)
const dbTesting = ref(false)
const dbTableData = ref([])
const currentDbEnvRow = ref(null)
const dbFormVisible = ref(false)
const dbIsEdit = ref(false)
const dbFormRef = ref(null)
const testingDbId = ref(null)

const DB_TYPE_LABELS = { mysql: 'MySQL', postgresql: 'PostgreSQL', sqlserver: 'SQL Server', oracle: 'Oracle', sqlite: 'SQLite' }
const dbTypeLabel = (t) => DB_TYPE_LABELS[t] || t || '—'

const defaultDbForm = () => ({
  id: null,
  name: '',
  db_type: 'mysql',
  db_host: '127.0.0.1',
  db_port: 3306,
  db_name: '',
  db_user: '',
  db_password: '',
  remark: '',
})

const dbForm = reactive(defaultDbForm())

const dbRules = {
  name: [{ required: true, message: '请输入数据库名称', trigger: 'blur' }],
  db_type: [{ required: true, message: '请选择数据库类型', trigger: 'change' }],
  db_name: [{ required: true, message: '请输入数据库名', trigger: 'blur' }],
}

const openDbDialog = (row) => {
  currentDbEnvRow.value = row
  dbDialogVisible.value = true
  loadDbConfigs()
}

const loadDbConfigs = async () => {
  if (!currentDbEnvRow.value) return
  dbLoading.value = true
  try {
    const res = await envConfigApi.listDbConfigs(currentDbEnvRow.value.id)
    dbTableData.value = res.data?.items || []
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    dbLoading.value = false
  }
}

const openDbFormDialog = (row) => {
  dbIsEdit.value = !!row
  Object.assign(dbForm, defaultDbForm())
  if (row) {
    Object.assign(dbForm, {
      id: row.id,
      name: row.name,
      db_type: row.db_type,
      db_host: row.db_host || '',
      db_port: row.db_port || 0,
      db_name: row.db_name || '',
      db_user: row.db_user || '',
      db_password: row.db_password || '',
      remark: row.remark || '',
    })
  }
  dbFormVisible.value = true
}

const onDbFormTypeChange = (val) => {
  if (val === 'sqlite') {
    dbForm.db_host = ''
    dbForm.db_port = 0
    dbForm.db_user = ''
    dbForm.db_password = ''
  } else {
    const cur = dbForm.db_port
    if (!cur || cur === 0 || Object.values(DB_DEFAULT_PORTS).includes(cur)) {
      dbForm.db_port = DB_DEFAULT_PORTS[val] || 3306
    }
    if (!dbForm.db_host) dbForm.db_host = '127.0.0.1'
    if (!dbForm.db_user) dbForm.db_user = 'root'
  }
}

// 校验并组装连接参数
const buildDbConnParams = () => {
  if (dbForm.db_type === 'sqlite') {
    if (!dbForm.db_name) {
      ElMessage.warning('请先填写数据库文件路径')
      return null
    }
  } else if (!dbForm.db_host || !dbForm.db_name || !dbForm.db_user) {
    ElMessage.warning('请先填写主机地址、数据库名、用户名')
    return null
  }
  return {
    db_type: dbForm.db_type,
    db_host: dbForm.db_host,
    db_port: dbForm.db_port,
    db_name: dbForm.db_name,
    db_user: dbForm.db_user,
    db_password: dbForm.db_password,
  }
}

// 表单内测试连接
const handleTestDbForm = async () => {
  const params = buildDbConnParams()
  if (!params) return
  dbTesting.value = true
  try {
    const res = await envConfigApi.testDbConfigConnection(params)
    ElMessage.success(res.message || '数据库连接成功')
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    dbTesting.value = false
  }
}

// 列表行测试连接
const handleTestDbConnection = async (row) => {
  testingDbId.value = row.id
  try {
    const res = await envConfigApi.testDbConfigConnection({
      db_type: row.db_type,
      db_host: row.db_host,
      db_port: row.db_port,
      db_name: row.db_name,
      db_user: row.db_user,
      db_password: row.db_password,
    })
    ElMessage.success(res.message || '数据库连接成功')
  } catch (e) {
    // 错误已由拦截器处理
  } finally {
    testingDbId.value = null
  }
}

const handleSaveDbConfig = async () => {
  await dbFormRef.value.validate(async (valid) => {
    if (!valid) return
    dbSaving.value = true
    try {
      const data = {
        name: dbForm.name,
        db_type: dbForm.db_type,
        db_host: dbForm.db_host,
        db_port: dbForm.db_port,
        db_name: dbForm.db_name,
        db_user: dbForm.db_user,
        db_password: dbForm.db_password,
        remark: dbForm.remark,
      }
      if (dbIsEdit.value) {
        await envConfigApi.updateDbConfig(dbForm.id, data)
        ElMessage.success('更新成功')
      } else {
        await envConfigApi.createDbConfig(currentDbEnvRow.value.id, data)
        ElMessage.success('创建成功')
      }
      dbFormVisible.value = false
      loadDbConfigs()
    } catch (e) {
      // 错误已由拦截器处理
    } finally {
      dbSaving.value = false
    }
  })
}

const handleDeleteDbConfig = (row) => {
  ElMessageBox.confirm(`确定删除数据库配置「${row.name}」吗？`, '提示', {
    confirmButtonText: '删除',
    cancelButtonText: '取消',
    type: 'warning',
  }).then(async () => {
    await envConfigApi.deleteDbConfig(row.id)
    ElMessage.success('删除成功')
    loadDbConfigs()
  }).catch(() => {})
}

onMounted(() => {
  loadData()
})
</script>

<style scoped>
.env-config-page {
  min-height: 100%;
}

.op-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  white-space: nowrap;
}

.db-conn {
  font-family: 'Courier New', Consolas, monospace;
  font-size: 12px;
  color: var(--text-secondary);
}

.empty-text {
  color: var(--text-placeholder, #c0c4cc);
}

/* 变量抽屉操作列：按钮不换行 */
.var-op-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  white-space: nowrap;
  flex-wrap: nowrap;
}

.var-op-cell :deep(.el-button + .el-button) {
  margin-left: 4px;
}

/* 环境变量抽屉 */
.var-drawer {
  padding: 0 4px;
}

.var-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.var-secret {
  color: var(--danger-color);
  font-weight: 600;
  letter-spacing: 1px;
}

/* 数据库配置弹窗 */
.db-toolbar {
  margin-bottom: 12px;
}

.db-op-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  white-space: nowrap;
}

.db-op-cell :deep(.el-button + .el-button) {
  margin-left: 4px;
}
</style>
