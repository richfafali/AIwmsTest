<template>
  <div class="chart-card">
    <div class="chart-title">缺陷趋势（近30天）</div>
    <div ref="chartRef" class="chart-box"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({ data: { type: Array, default: () => [] } })
const chartRef = ref(null)
let chart = null

const render = () => {
  if (!chart) return
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, data: ['新增', '修复', '关闭'] },
    grid: { left: 40, right: 20, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: props.data.map(i => i.date), axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value' },
    series: [
      { name: '新增', type: 'line', stack: 'total', data: props.data.map(i => i.new_count), itemStyle: { color: '#f56c6c' }, areaStyle: { opacity: 0.2 } },
      { name: '修复', type: 'line', stack: 'total', data: props.data.map(i => i.fixed_count), itemStyle: { color: '#e6a23c' } },
      { name: '关闭', type: 'line', stack: 'total', data: props.data.map(i => i.closed_count), itemStyle: { color: '#67c23a' } },
    ],
  })
}

onMounted(() => { chart = echarts.init(chartRef.value); render() })
onBeforeUnmount(() => { chart && chart.dispose() })
watch(() => props.data, render, { deep: true })
</script>
