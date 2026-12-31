<template>
  <div class="page-container">
    <div class="page-header"><h2>安全审计</h2><el-button @click="load(true)">刷新</el-button></div>
    <el-table :data="rows" v-loading="loading" border>
      <el-table-column prop="created_at" label="时间" min-width="180" />
      <el-table-column prop="actor_id" label="账号编号" width="100" />
      <el-table-column prop="action" label="操作" min-width="240" />
      <el-table-column prop="resource_id" label="资源编号" width="100" />
      <el-table-column prop="result" label="结果" width="120" />
      <el-table-column prop="trace_id" label="追踪编号" min-width="250" />
    </el-table>
    <el-button :disabled="!hasMore" :loading="loading" @click="load(false)">加载更早记录</el-button>
  </div>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import http from '../../api/http'
const rows = ref([]), loading = ref(false), hasMore = ref(false)
async function load(reset) {
  loading.value = true
  try {
    const before = reset ? undefined : rows.value.at(-1)?.id
    const response = await http.get('/audit-events', { params: { before_id: before, size: 50 } })
    rows.value = reset ? response.data.items : rows.value.concat(response.data.items)
    hasMore.value = response.data.items.length === 50
  } catch { rows.value = []; hasMore.value = false } finally { loading.value = false }
}
onMounted(() => load(true))
</script>
