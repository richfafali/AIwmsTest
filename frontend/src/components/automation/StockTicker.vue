<template>
  <div class="stock-ticker" :class="{ 'is-collapsed': collapsed }" @click="onBarClick">
    <div class="st-row">
      <span class="st-clock">{{ clock }}</span>

      <template v-if="!collapsed">
        <div
          ref="itemsRef"
          class="st-items"
          :class="{ 'is-dragging': dragging }"
          @mousedown="onDragStart"
        >
          <div v-for="s in items" :key="s.id" class="st-item">
            <span class="st-name">{{ s.name }}</span>
            <span class="st-colon">:</span>
            <span class="st-price" :class="dirCls(s)">{{ fmt(s.price) }}</span>
            <span class="st-chg" :class="dirCls(s)">({{ signed(s.change) }}, {{ signed(s.change_pct) }}%)</span>
            <el-icon class="st-del" title="移除" @click.stop="remove(s)"><Close /></el-icon>
          </div>
          <span v-if="!items.length" class="st-empty">暂无监控股票，请在右侧输入代码或中文名称添加</span>
        </div>

        <div class="st-add" @click.stop>
          <el-autocomplete
            v-model="keyword"
            :fetch-suggestions="fetchSuggestions"
            placeholder="输入股票代码或中文名称"
            clearable
            class="st-input"
            @select="onPick"
            @keyup.enter="handleAdd"
          />
          <el-button type="primary" @click="handleAdd">添加</el-button>
        </div>
      </template>
      <span v-else class="st-brief">行情监控 · 共 {{ items.length }} 只（点击展开）</span>

      <el-icon class="st-toggle" :title="collapsed ? '展开' : '收缩'" @click.stop="collapsed = !collapsed">
        <ArrowUp v-if="!collapsed" />
        <ArrowDown v-else />
      </el-icon>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowDown, ArrowUp, Close } from '@element-plus/icons-vue'
import { stockApi } from '../../api/stock'

const collapsed = ref(false)
const items = ref([])
const clock = ref('')
const keyword = ref('')
const picked = ref(null)

let timer = null
let busy = false

// 每秒刷新：时钟 + 行情
const load = async () => {
  if (busy) return
  busy = true
  try {
    const res = await stockApi.list()
    items.value = res.data.items || []
  } catch (e) {
    // 静默失败，保留上一次数据
  } finally {
    busy = false
  }
}

const tickClock = () => {
  clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

const fmt = (v) => (v == null ? '--' : Number(v).toFixed(2))
const signed = (v) => (v == null ? '--' : (v > 0 ? '+' : '') + Number(v).toFixed(2))
// A股习惯：涨红跌绿
const dirCls = (s) => (s.change > 0 ? 'up' : s.change < 0 ? 'down' : 'flat')

// 中文名称 / 数字代码均可查询
const fetchSuggestions = async (query, cb) => {
  if (!query) {
    cb([])
    return
  }
  try {
    const res = await stockApi.search(query)
    cb((res.data.items || []).map((it) => ({ ...it, value: `${it.name} ${it.code}` })))
  } catch (e) {
    cb([])
  }
}

const onPick = (item) => {
  picked.value = item
}

const handleAdd = async () => {
  const kw = (keyword.value || '').trim()
  if (!kw) {
    ElMessage.warning('请输入股票代码或名称')
    return
  }
  // 优先用下拉选中的项，否则按输入内容查询取最匹配的一条
  let target = picked.value && picked.value.value === kw ? picked.value : null
  if (!target) {
    try {
      const res = await stockApi.search(kw)
      const list = res.data.items || []
      if (!list.length) {
        ElMessage.warning('未找到匹配的股票')
        return
      }
      target = list[0]
    } catch (e) {
      return
    }
  }
  try {
    const res = await stockApi.add({ market: target.market, code: target.code, name: target.name })
    ElMessage.success(res.message || '已添加')
    keyword.value = ''
    picked.value = null
    await load()
  } catch (e) {
    // 拦截器已提示
  }
}

const remove = async (s) => {
  try {
    await stockApi.remove(s.id)
    ElMessage.success('已移除')
    await load()
  } catch (e) {
    // 拦截器已提示
  }
}

// 行情项左右拖动滚动
const itemsRef = ref(null)
const dragging = ref(false)
const suppressClick = ref(false)
let drag = null

const onDragStart = (e) => {
  if (!itemsRef.value) return
  drag = { x: e.clientX, left: itemsRef.value.scrollLeft, moved: false }
  dragging.value = true
  window.addEventListener('mousemove', onDragMove)
  window.addEventListener('mouseup', onDragEnd)
}

const onDragMove = (e) => {
  if (!drag || !itemsRef.value) return
  const dx = e.clientX - drag.x
  if (Math.abs(dx) > 4) drag.moved = true
  if (drag.moved) {
    itemsRef.value.scrollLeft = drag.left - dx
    e.preventDefault()
  }
}

const onDragEnd = () => {
  suppressClick.value = !!(drag && drag.moved)
  drag = null
  dragging.value = false
  window.removeEventListener('mousemove', onDragMove)
  window.removeEventListener('mouseup', onDragEnd)
  // 拖拽结束后紧随的 click 不再触发展开/收起
  window.setTimeout(() => {
    suppressClick.value = false
  }, 0)
}

// 点击行情条任意位置即可收起/展开
const onBarClick = () => {
  if (suppressClick.value) return
  collapsed.value = !collapsed.value
}

onMounted(() => {
  tickClock()
  load()
  timer = setInterval(() => {
    tickClock()
    load()
  }, 1000)
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
  window.removeEventListener('mousemove', onDragMove)
  window.removeEventListener('mouseup', onDragEnd)
})
</script>

<style scoped>
.stock-ticker {
  background: var(--bg-card, #fff);
  border: 1px solid var(--border-color, #ebeef5);
  border-radius: var(--radius-base, 8px);
  box-shadow: var(--shadow-base);
  cursor: pointer;
  flex-shrink: 0;
}
.st-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 5px 12px;
  min-height: 40px;
}
.st-clock {
  flex-shrink: 0;
  font-family: Consolas, Monaco, monospace;
  font-size: 13px;
  color: var(--text-regular);
}
.st-items {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 18px;
  overflow-x: auto;
  white-space: nowrap;
  scrollbar-width: none;
  cursor: grab;
  user-select: none;
}
.st-items.is-dragging {
  cursor: grabbing;
}
.st-items::-webkit-scrollbar {
  height: 0;
}
.st-item {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 13px;
}
.st-name {
  color: var(--text-primary);
}
.st-price,
.st-chg {
  font-family: Consolas, Monaco, monospace;
}
.up {
  color: #f56c6c;
}
.down {
  color: #67c23a;
}
.flat {
  color: #909399;
}
.st-del {
  margin-left: 3px;
  font-size: 12px;
  color: #c0c4cc;
  cursor: pointer;
  opacity: 0.5;
  transition: all 0.2s ease;
}
.st-del:hover {
  color: #f56c6c;
  opacity: 1;
}
.st-empty {
  font-size: 12px;
  color: #c0c4cc;
}
.st-add {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 8px;
}
.st-input {
  width: 220px;
}
.st-brief {
  flex: 1;
  font-size: 12px;
  color: var(--text-secondary);
}
.st-toggle {
  flex-shrink: 0;
  font-size: 16px;
  color: #909399;
  cursor: pointer;
  transition: color 0.2s ease;
}
.st-toggle:hover {
  color: var(--primary-color);
}
.is-collapsed .st-row {
  min-height: 34px;
}
</style>
