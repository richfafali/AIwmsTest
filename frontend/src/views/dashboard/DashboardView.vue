<template>
  <div class="page-container dashboard-page">
    <div class="page-header dashboard-header">
      <div>
        <h2>数据看板</h2>
        <p class="dashboard-subtitle">测试质量与执行情况一览</p>
      </div>
      <div class="dashboard-actions">
        <span v-if="lastUpdated" class="dashboard-updated">更新于 {{ lastUpdated }}</span>
        <el-button :icon="Refresh" @click="loadAll" :loading="loading">刷新数据</el-button>
      </div>
    </div>
    <KpiCards :data="overview" />
    <section class="dashboard-section">
      <div class="dashboard-section-heading">
        <h3>执行概况</h3>
        <span>当前测试活动分布</span>
      </div>
      <div class="chart-grid">
        <ProgressChart :data="progress" />
        <PriorityPieChart :data="priority" />
      </div>
    </section>
    <section class="dashboard-section">
      <div class="dashboard-section-heading">
        <h3>质量趋势</h3>
        <span>覆盖率、通过率与缺陷变化</span>
      </div>
      <div class="chart-grid">
        <ModuleCoverageChart :data="moduleCov" />
        <PassRateTrendChart :data="passTrend" />
        <div class="dashboard-wide-chart">
          <DefectTrendChart :data="defectTrend" />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import KpiCards from '../../components/charts/KpiCards.vue'
import ProgressChart from '../../components/charts/ProgressChart.vue'
import PriorityPieChart from '../../components/charts/PriorityPieChart.vue'
import ModuleCoverageChart from '../../components/charts/ModuleCoverageChart.vue'
import PassRateTrendChart from '../../components/charts/PassRateTrendChart.vue'
import DefectTrendChart from '../../components/charts/DefectTrendChart.vue'
import { dashboardApi } from '../../api/dashboard'

const loading = ref(false)
const lastUpdated = ref('')
const overview = ref({})
const progress = ref({})
const priority = ref([])
const moduleCov = ref([])
const passTrend = ref([])
const defectTrend = ref([])

const loadAll = async () => {
  loading.value = true
  try {
    const [ov, pg, pr, mc, pt, dt] = await Promise.all([
      dashboardApi.overview(),
      dashboardApi.executionProgress(),
      dashboardApi.priorityDistribution(),
      dashboardApi.moduleCoverage(),
      dashboardApi.passRateTrend(30),
      dashboardApi.defectTrend(30),
    ])
    overview.value = ov.data
    progress.value = pg.data
    priority.value = pr.data
    moduleCov.value = mc.data
    passTrend.value = pt.data
    defectTrend.value = dt.data
    lastUpdated.value = new Intl.DateTimeFormat('zh-CN', { hour: '2-digit', minute: '2-digit' }).format(new Date())
  } finally {
    loading.value = false
  }
}

onMounted(loadAll)
</script>
