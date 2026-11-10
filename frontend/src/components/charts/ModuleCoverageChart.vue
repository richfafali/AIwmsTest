<template>
  <div class="chart-card">
    <div class="chart-title">WMS模块覆盖情况</div>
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
  const modules = props.data.map(i => i.wms_module)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, data: ['用例数', '已执行', '通过率'] },
    grid: { left: 40, right: 50, top: 20, bottom: 40 },
    xAxis: { type: 'category', data: modules },
    yAxis: [
      { type: 'value', name: '数量' },
      { type: 'value', name: '通过率%', max: 100, axisLabel: { formatter: '{value}%' } },
    ],
    series: [
      { name: '用例数', type: 'bar', data: props.data.map(i => i.case_count), itemStyle: { color: '#409eff' } },
      { name: '已执行', type: 'bar', data: props.data.map(i => i.executed_count), itemStyle: { color: '#67c23a' } },
      { name: '通过率', type: 'line', yAxisIndex: 1, data: props.data.map(i => i.pass_rate), itemStyle: { color: '#e6a23c' } },
    ],
  })
}

onMounted(() => { chart = echarts.init(chartRef.value); render() })
onBeforeUnmount(() => { chart && chart.dispose() })
watch(() => props.data, render, { deep: true })
</script>
