<template>
  <div class="chart-card">
    <div class="chart-title">用例优先级分布</div>
    <div ref="chartRef" class="chart-box"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({ data: { type: Array, default: () => [] } })
const chartRef = ref(null)
let chart = null

const colorMap = { P0: '#f56c6c', P1: '#e6a23c', P2: '#409eff', P3: '#909399' }

const render = () => {
  if (!chart) return
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0 },
    series: [{
      type: 'pie',
      radius: '65%',
      label: { formatter: '{b}: {c}' },
      data: props.data.map(i => ({ name: i.name, value: i.value, itemStyle: { color: colorMap[i.name] || '#409eff' } })),
    }],
  })
}

onMounted(() => { chart = echarts.init(chartRef.value); render() })
onBeforeUnmount(() => { chart && chart.dispose() })
watch(() => props.data, render, { deep: true })
</script>
