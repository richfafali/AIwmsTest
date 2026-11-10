<template>
  <div class="page-container">
    <div class="page-header">
      <h2>执行报告</h2>
    </div>

    <div class="filter-bar">
      <el-select v-model="filters.run_type" placeholder="类型" clearable style="width: 120px">
        <el-option label="用例" value="case" />
        <el-option label="场景" value="flow" />
        <el-option label="任务" value="task" />
      </el-select>
      <el-select v-model="filters.status" placeholder="状态" clearable style="width: 140px">
        <el-option v-for="s in statuses" :key="s" :label="s" :value="s" />
      </el-select>
      <el-input v-model="filters.keyword" placeholder="编号/名称" clearable style="width: 220px" @keyup.enter="loadData" />
      <el-button type="primary" :icon="Search" @click="loadData">查询</el-button>
      <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
      <el-button :icon="Refresh" @click="loadData">刷新</el-button>
    </div>

    <el-table
      :data="tableData"
      border
      fit
      style="width: 100%; cursor: pointer;"
      v-loading="loading"
      @row-click="goDetail"
    >
      <el-table-column prop="run_no" label="执行编号" width="170" align="center" />
      <el-table-column prop="name" label="名称" min-width="200" show-overflow-tooltip />
      <el-table-column prop="run_type" label="类型" width="90" align="center">
        <template #default="{ row }">
          <el-tag :type="runTypeTag(row.run_type)" size="small">{{ runTypeLabel(row.run_type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="trigger" label="触发方式" width="100" align="center">
        <template #default="{ row }">{{ triggerLabel(row.trigger) }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="100" align="center">
        <template #default="{ row }">
          <el-tag :type="statusTag(row.status)" size="small">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="total" label="总数" width="70" align="center" />
      <el-table-column prop="passed" label="通过" width="70" align="center" />
      <el-table-column prop="failed" label="失败" width="70" align="center" />
      <el-table-column prop="blocked" label="阻塞" width="70" align="center" />
      <el-table-column prop="skipped" label="跳过" width="70" align="center" />
      <el-table-column label="通过率" width="150" align="center">
        <template #default="{ row }">
          <el-progress :percentage="row.pass_rate || 0" :stroke-width="14" :status="passRateStatus(row.pass_rate)" />
        </template>
      </el-table-column>
      <el-table-column prop="started_at" label="开始时间" width="170" align="center" />
      <el-table-column label="耗时(ms)" width="100" align="center">
        <template #default="{ row }">{{ row.duration ?? '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="250" align="center" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click.stop="goDetail(row)">查看详情</el-button>
          <el-button size="small" @click.stop="handleExport(row, 'html')">导出 HTML</el-button>
          <el-button size="small" @click.stop="handleExport(row, 'csv')">导出 CSV</el-button>
        </template>
      </el-table-column>
    </el-table>

    <PaginationBar
      :page="pagination.page"
      :size="pagination.size"
      :total="pagination.total"
      @update:page="(v) => { pagination.page = v; loadData() }"
      @update:size="(v) => { pagination.size = v; pagination.page = 1 }"
      @change="loadData"
    />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { apiRunApi } from '../../api/apiRun'
import PaginationBar from '../../components/common/PaginationBar.vue'

const router = useRouter()

const statuses = ['运行中', '成功', '失败', '部分失败']

const loading = ref(false)
const tableData = ref([])
const filters = reactive({ run_type: '', status: '', keyword: '' })
const pagination = reactive({ page: 1, size: 20, total: 0 })

const statusTag = (s) => ({ '运行中': 'info', '成功': 'success', '失败': 'danger', '部分失败': 'warning' }[s] || 'info')
const runTypeTag = (t) => ({ case: 'primary', flow: 'warning', task: 'success' }[t] || 'info')
const runTypeLabel = (t) => ({ case: '用例', flow: '场景', task: '任务' }[t] || t)
const triggerLabel = (t) => ({ manual: '手动', cron: '定时' }[t] || t)
const passRateStatus = (rate) => {
  const r = rate || 0
  if (r >= 100) return 'success'
  if (r < 60) return 'exception'
  return ''
}

const loadData = async () => {
  loading.value = true
  try {
    const res = await apiRunApi.list({ ...filters, page: pagination.page, size: pagination.size })
    tableData.value = res.data.items
    pagination.total = res.data.total
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  Object.assign(filters, { run_type: '', status: '', keyword: '' })
  pagination.page = 1
  loadData()
}

const goDetail = (row) => {
  router.push(`/automation/runs/${row.id}`)
}

const handleExport = async (row, format) => {
  const res = await apiRunApi.exportRun(row.id, format)
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `run_${row.run_no || row.id}.${format === 'html' ? 'html' : 'csv'}`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}

onMounted(loadData)
</script>
