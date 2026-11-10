<template>
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-icon" style="background: linear-gradient(135deg, #409eff, #66b1ff)">
        <el-icon size="24"><Document /></el-icon>
      </div>
      <div class="kpi-content">
        <div class="kpi-value">{{ data.total_cases }}</div>
        <div class="kpi-label">测试用例</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon" style="background: linear-gradient(135deg, #67c23a, #85ce61)">
        <el-icon size="24"><Calendar /></el-icon>
      </div>
      <div class="kpi-content">
        <div class="kpi-value">{{ data.total_plans }}</div>
        <div class="kpi-label">测试计划</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon" style="background: linear-gradient(135deg, #909399, #a6a9ad)">
        <el-icon size="24"><Tickets /></el-icon>
      </div>
      <div class="kpi-content">
        <div class="kpi-value">{{ data.total_executions }}</div>
        <div class="kpi-label">执行记录</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon" style="background: linear-gradient(135deg, #67c23a, #95d475)">
        <el-icon size="24"><CircleCheck /></el-icon>
      </div>
      <div class="kpi-content">
        <div class="kpi-value" style="color: var(--success-color)">{{ data.pass_rate }}%</div>
        <div class="kpi-label">整体通过率</div>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon" style="background: linear-gradient(135deg, #f56c6c, #f78989)">
        <el-icon size="24"><Warning /></el-icon>
      </div>
      <div class="kpi-content">
        <div class="kpi-value" style="color: var(--danger-color)">{{ data.pending_defects }}</div>
        <div class="kpi-label">待处理缺陷</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  data: { type: Object, default: () => ({}) },
})
</script>
