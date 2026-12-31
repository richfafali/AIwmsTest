<template>
  <div class="page-container">
    <div class="page-header">
      <h2>环境信息</h2>
      <el-button v-if="can('POST', '/api/env-configs/metadata')" type="primary" @click="open()">新增环境</el-button>
    </div>
    <el-table v-loading="loading" :data="rows" border>
      <el-table-column prop="name" label="名称" />
      <el-table-column prop="category" label="类别" />
      <el-table-column prop="env_type" label="环境" />
      <el-table-column prop="site" label="站点" />
      <el-table-column prop="status" label="状态" />
      <el-table-column label="操作">
        <template #default="{ row }">
          <el-button v-if="can('PUT', `/api/env-configs/${row.id}/metadata`)" link @click="open(row)">编辑</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination v-model:current-page="page" :total="total" :page-size="20" layout="prev, pager, next" @current-change="load" />
    <el-dialog v-model="visible" title="环境信息" width="480px">
      <el-form label-width="80px" @submit.prevent="save">
        <el-form-item v-for="field in fields" :key="field.key" :label="field.label">
          <el-input v-model="form[field.key]" :maxlength="field.max" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status"><el-option label="禁用" value="禁用" /><el-option label="启用" value="启用" /></el-select>
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="visible = false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存</el-button></template>
    </el-dialog>
  </div>
</template>
<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '../../api/http'
import { useAuthStore } from '../../stores/auth'
import { canRequest } from '../../security/access'
const auth = useAuthStore()
const can = (method, path) => canRequest(auth.user, method, path)
const fields = [{ key: 'name', label: '名称', max: 64 }, { key: 'category', label: '类别', max: 16 },
  { key: 'env_type', label: '环境', max: 16 }, { key: 'site', label: '站点', max: 16 }, { key: 'system_type', label: '系统类型', max: 16 }]
const rows = ref([]), total = ref(0), page = ref(1), loading = ref(false), saving = ref(false), visible = ref(false), editingId = ref(null)
const form = reactive({})
function open(row) {
  editingId.value = row?.id || null
  for (const field of fields) form[field.key] = row?.[field.key] || ''
  form.status = row?.status || '禁用'
  visible.value = true
}
async function load() {
  loading.value = true
  try {
    const response = await http.get('/env-configs/metadata', { params: { page: page.value, size: 20 } })
    rows.value = response.data.items
    total.value = response.data.total
  } catch { rows.value = []; total.value = 0 } finally { loading.value = false }
}
async function save() {
  const method = editingId.value ? 'PUT' : 'POST'
  const path = editingId.value ? `/api/env-configs/${editingId.value}/metadata` : '/api/env-configs/metadata'
  if (!can(method, path)) return
  if (!form.name.trim() || !form.category.trim() || !form.env_type.trim()) { ElMessage.warning('请填写名称、类别和环境'); return }
  saving.value = true
  try {
    await http.request({ method, url: path.slice(4), data: { ...form } })
    visible.value = false
    await load()
  } catch { /* Shared HTTP handler displays the safe server message. */ } finally { saving.value = false }
}
onMounted(load)
</script>
