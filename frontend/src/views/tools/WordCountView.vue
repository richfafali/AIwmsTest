<template>
  <div class="page-container word-count-page">
    <div class="page-header">
      <h2>在线字数统计</h2>
      <div class="page-header-right">
        <el-button :icon="DocumentCopy" :disabled="!text" @click="copyText">复制</el-button>
        <el-button :icon="Delete" :disabled="!text" @click="clearText">清空</el-button>
      </div>
    </div>

    <div class="wc-layout">
      <!-- 输入区 -->
      <div class="wc-editor-card">
        <el-input
          v-model="text"
          type="textarea"
          :rows="18"
          resize="none"
          placeholder="请输入或粘贴需要统计的文本内容，统计结果将实时更新..."
        />
        <div class="wc-editor-footer">
          <span>已输入 {{ text.length }} 个字符</span>
        </div>
      </div>

      <!-- 统计区 -->
      <div class="wc-stats-grid">
        <div v-for="s in stats" :key="s.label" class="stat-card">
          <div class="stat-icon" :style="{ background: s.bg, color: s.color }">
            <el-icon :size="20"><component :is="s.icon" /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ s.value }}</div>
            <div class="stat-label">{{ s.label }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { DocumentCopy, Delete } from '@element-plus/icons-vue'

const text = ref('')

const countMatch = (re) => (text.value.match(re) || []).length

const stats = computed(() => {
  const t = text.value
  const chinese = countMatch(/[一-龥]/g)
  const letters = countMatch(/[a-zA-Z]/g)
  const digits = countMatch(/[0-9]/g)
  const words = countMatch(/[a-zA-Z]+(?:[-'][a-zA-Z]+)*/g)
  const punct = countMatch(/[,.!?;:'"()[\]{}<>《》、，。！？；：“”‘’（）【】…—·~～￥#@&*+=\-_/\\|]/g)
  const noSpace = t.replace(/\s/g, '').length
  const lines = t ? t.split('\n').length : 0
  const paragraphs = t.trim() ? t.trim().split(/\n\s*\n/).filter((p) => p.trim()).length : 0
  const readingMin = t.trim() ? Math.max(Math.round(((chinese + words) / 400) * 10) / 10, 0.1) : 0

  return [
    { label: '字符总数', value: t.length, icon: 'Document', color: '#409eff', bg: 'rgba(64,158,255,0.12)' },
    { label: '字符数（不含空格）', value: noSpace, icon: 'Remove', color: '#13c2c2', bg: 'rgba(19,194,194,0.12)' },
    { label: '汉字数量', value: chinese, icon: 'EditPen', color: '#e6a23c', bg: 'rgba(230,162,60,0.12)' },
    { label: '英文字母', value: letters, icon: 'Aim', color: '#9c27b0', bg: 'rgba(156,39,176,0.12)' },
    { label: '英文单词', value: words, icon: 'Collection', color: '#673ab7', bg: 'rgba(103,58,183,0.12)' },
    { label: '数字', value: digits, icon: 'Odometer', color: '#f56c6c', bg: 'rgba(245,108,108,0.12)' },
    { label: '标点符号', value: punct, icon: 'MoreFilled', color: '#795548', bg: 'rgba(121,85,72,0.12)' },
    { label: '行数', value: lines, icon: 'Expand', color: '#607d8b', bg: 'rgba(96,125,139,0.12)' },
    { label: '段落数', value: paragraphs, icon: 'Files', color: '#009688', bg: 'rgba(0,150,136,0.12)' },
    { label: '预计阅读时长', value: readingMin ? `${readingMin} 分钟` : '0 分钟', icon: 'Timer', color: '#67c23a', bg: 'rgba(103,194,58,0.12)' },
  ]
})

const copyText = async () => {
  try {
    await navigator.clipboard.writeText(text.value)
    ElMessage.success('已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请手动选择复制')
  }
}

const clearText = () => {
  text.value = ''
}
</script>

<style scoped>
.wc-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.wc-editor-card {
  padding: 18px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
}

.wc-editor-card :deep(.el-textarea__inner) {
  font-size: 14px;
  line-height: 1.8;
}

.wc-editor-footer {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-secondary);
  text-align: right;
}

.wc-stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
  transition: all 0.3s ease;
}

.stat-card:hover {
  box-shadow: var(--shadow-hover);
  transform: translateY(-2px);
}

.stat-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-value {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.stat-label {
  margin-top: 3px;
  font-size: 12px;
  color: var(--text-secondary);
}

@media (max-width: 1100px) {
  .wc-layout {
    grid-template-columns: 1fr;
  }
  .wc-stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
