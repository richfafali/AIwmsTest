<template>
  <div class="chart-card">
    <div class="chart-title">执行进度分布</div>
    <div ref="chartRef" class="chart-box"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({ data: { type: Object, default: () => ({}) } })
const chartRef = ref(null)
let chart = null

const render = () => {
  if (!chart) return
  const d = props.data
  chart.setOption({
    tooltip: { trigger: 'item' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie',
      radius: ['45%', '70%'],
      avoidLabelOverlap: false,
      label: { show: true, formatter: '{b}: {c}' },
      data: [
        { name: '通过', value: d.passed || 0, itemStyle: { color: '#67c23a' } },
        { name: '失败', value: d.failed || 0, itemStyle: { color: '#f56c6c' } },
        { name: '阻塞', value: d.blocked || 0, itemStyle: { color: '#e6a23c' } },
        { name: '跳过', value: d.skipped || 0, itemStyle: { color: '#909399' } },
        { name: '未执行', value: d.pending || 0, itemStyle: { color: '#c0c4cc' } },
      ],
    }],
  })
}

onMounted(() => { chart = echarts.init(chartRef.value); render() })
onBeforeUnmount(() => { chart && chart.dispose() })
watch(() => props.data, render, { deep: true })
</script>
