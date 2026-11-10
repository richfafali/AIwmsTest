<template>
  <div class="pagination-bar">
    <div class="pagination-inner">
      <span class="page-range">第{{ rangeStart }}-{{ rangeEnd }}条 / 总共 {{ total }} 条</span>
      <el-pagination
        background
        :current-page="page"
        :page-size="size"
        :total="total"
        :page-sizes="pageSizes"
        layout="slot, prev, pager, next, sizes, jumper"
        @update:current-page="onPageChange"
        @update:page-size="onSizeChange"
      >
        <span class="page-slot-hide"></span>
      </el-pagination>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, default: 1 },
  size: { type: Number, default: 20 },
  total: { type: Number, default: 0 },
  pageSizes: { type: Array, default: () => [10, 20, 30, 50, 100] },
})

const emit = defineEmits(['update:page', 'update:size', 'change'])

const rangeStart = computed(() => (props.total === 0 ? 0 : (props.page - 1) * props.size + 1))
const rangeEnd = computed(() => Math.min(props.page * props.size, props.total))

const onPageChange = (val) => {
  emit('update:page', val)
  emit('change')
}

const onSizeChange = (val) => {
  emit('update:size', val)
  emit('update:page', 1)
  emit('change')
}
</script>

<style scoped>
.pagination-bar {
  position: fixed;
  bottom: 0;
  left: var(--content-left, 220px);
  right: 0;
  padding: 8px 24px;
  background: #fff;
  border-top: 1px solid var(--border-color, #ebeef5);
  box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.06);
  z-index: 100;
  transition: left 0.3s ease;
}

.pagination-inner {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 16px;
}

.page-range {
  font-size: 13px;
  color: var(--text-regular, #606266);
  white-space: nowrap;
}

.page-slot-hide {
  display: none;
}

.pagination-inner :deep(.el-pagination) {
  margin: 0;
}

.pagination-inner :deep(.el-pagination .el-pagination__jump) {
  margin-left: 8px;
}
</style>
