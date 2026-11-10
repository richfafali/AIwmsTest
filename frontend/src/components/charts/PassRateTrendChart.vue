<template>
  <div class="chart-card">
    <div class="chart-title">通过率趋势（近30天）</div>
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
    grid: { left: 40, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: props.data.map(i => i.date), axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', max: 100, axisLabel: { formatter: '{value}%' } },
    series: [{
      type: 'line',
      smooth: true,
      data: props.data.map(i => i.value),
      areaStyle: { opacity: 0.15 },
      itemStyle: { color: '#409eff' },
    }],
  })
}

onMounted(() => { chart = echarts.init(chartRef.value); render() })
onBeforeUnmount(() => { chart && chart.dispose() })
watch(() => props.data, render, { deep: true })
</script>
