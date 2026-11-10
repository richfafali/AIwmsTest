<template>
  <div class="page-container qrcode-page">
    <div class="page-header">
      <h2>二维码生成器</h2>
    </div>

    <div class="qr-layout">
      <!-- 左侧：内容 + 参数设置 -->
      <div class="qr-card settings-card">
        <div class="card-title">二维码内容</div>
        <el-input
          v-model="content"
          type="textarea"
          :rows="5"
          resize="none"
          maxlength="800"
          show-word-limit
          placeholder="输入文本、网址等内容，自动生成二维码..."
        />

        <div class="card-title" style="margin-top: 22px">参数设置</div>
        <el-form label-width="80px" label-position="left" class="qr-form">
          <el-form-item label="尺寸">
            <el-slider v-model="size" :min="128" :max="512" :step="8" show-input :show-input-controls="false" />
          </el-form-item>
          <el-form-item label="容错率">
            <el-radio-group v-model="level">
              <el-radio-button value="L">L 7%</el-radio-button>
              <el-radio-button value="M">M 15%</el-radio-button>
              <el-radio-button value="Q">Q 25%</el-radio-button>
              <el-radio-button value="H">H 30%</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="边距">
            <el-radio-group v-model="margin">
              <el-radio-button :value="0">无</el-radio-button>
              <el-radio-button :value="1">窄</el-radio-button>
              <el-radio-button :value="2">标准</el-radio-button>
              <el-radio-button :value="4">宽</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="前景色">
            <el-color-picker v-model="dark" />
            <span class="color-hex">{{ dark }}</span>
          </el-form-item>
          <el-form-item label="背景色">
            <el-color-picker v-model="light" />
            <span class="color-hex">{{ light }}</span>
          </el-form-item>
        </el-form>

        <div class="quick-panel">
          <div class="quick-title">快速填充</div>
          <div class="quick-btns">
            <el-button size="small" @click="fill('current')">当前页面地址</el-button>
            <el-button size="small" @click="fill('demo')">示例文本</el-button>
            <el-button size="small" @click="content = ''">清空</el-button>
          </div>
        </div>
      </div>

      <!-- 右侧：预览 + 操作 -->
      <div class="qr-card preview-card">
        <div class="card-title">预览</div>
        <div class="canvas-box">
          <canvas
            ref="canvasRef"
            v-show="hasCode"
            :style="{ width: previewSize + 'px', height: previewSize + 'px' }"
          ></canvas>
          <div v-if="!hasCode && !error" class="empty-tip">
            <el-icon :size="44" color="#c0c4cc"><Grid /></el-icon>
            <span>输入内容后自动生成二维码</span>
          </div>
          <div v-if="error" class="empty-tip error">
            <el-icon :size="44" color="#f56c6c"><WarningFilled /></el-icon>
            <span>{{ error }}</span>
          </div>
        </div>
        <div class="preview-info" v-if="hasCode">
          <span>{{ size }} × {{ size }} px</span>
          <span>容错 {{ level }}</span>
        </div>
        <div class="preview-actions">
          <el-button type="primary" :icon="Download" :disabled="!hasCode" @click="download">下载 PNG</el-button>
          <el-button :icon="DocumentCopy" :disabled="!hasCode" @click="copyImage">复制图片</el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, DocumentCopy, Grid, WarningFilled } from '@element-plus/icons-vue'
import QRCode from 'qrcode'

const content = ref('')
const size = ref(300)
const level = ref('M')
const margin = ref(2)
const dark = ref('#000000')
const light = ref('#ffffff')

const canvasRef = ref(null)
const hasCode = ref(false)
const error = ref('')

const previewSize = computed(() => Math.min(size.value, 360))

const generate = async () => {
  const text = content.value.trim()
  if (!text) {
    hasCode.value = false
    error.value = ''
    return
  }
  try {
    await QRCode.toCanvas(canvasRef.value, text, {
      width: size.value,
      margin: margin.value,
      errorCorrectionLevel: level.value,
      color: { dark: dark.value, light: light.value },
    })
    hasCode.value = true
    error.value = ''
  } catch (e) {
    hasCode.value = false
    error.value = '生成失败：内容过长，请缩短文本或降低容错率'
  }
}

let timer = null
watch([content, size, level, margin, dark, light], () => {
  clearTimeout(timer)
  timer = setTimeout(generate, 300)
})

onMounted(generate)

const fill = (type) => {
  if (type === 'current') content.value = window.location.origin
  else content.value = 'WMS 智测平台 - 在线二维码生成器'
}

const download = () => {
  const a = document.createElement('a')
  a.href = canvasRef.value.toDataURL('image/png')
  a.download = `qrcode-${Date.now()}.png`
  a.click()
  ElMessage.success('二维码已下载')
}

const copyImage = async () => {
  try {
    const blob = await new Promise((resolve) => canvasRef.value.toBlob(resolve, 'image/png'))
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })])
    ElMessage.success('图片已复制到剪贴板')
  } catch {
    ElMessage.error('复制失败，请使用下载功能')
  }
}
</script>

<style scoped>
.qr-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.qr-card {
  padding: 20px 24px;
  background: var(--bg-card);
  border-radius: var(--radius-base);
  box-shadow: var(--shadow-base);
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 14px;
  padding-left: 10px;
  border-left: 3px solid var(--primary-color);
}

.qr-form :deep(.el-form-item) {
  margin-bottom: 16px;
}

.qr-form :deep(.el-slider) {
  width: 100%;
}

.color-hex {
  margin-left: 10px;
  font-size: 12px;
  color: var(--text-secondary);
  font-family: Consolas, monospace;
  text-transform: uppercase;
}

.quick-panel {
  margin-top: 8px;
  padding-top: 16px;
  border-top: 1px dashed var(--border-color);
}

.quick-title {
  font-size: 12px;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.quick-btns {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.quick-btns .el-button + .el-button {
  margin-left: 0;
}

.preview-card {
  display: flex;
  flex-direction: column;
}

.canvas-box {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 380px;
  border: 1px dashed var(--border-color);
  border-radius: var(--radius-base);
  background: repeating-conic-gradient(#fafafa 0% 25%, #fff 0% 50%) 0 0 / 20px 20px;
  overflow: hidden;
}

.canvas-box canvas {
  border-radius: 4px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.12);
}

.empty-tip {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.empty-tip.error {
  color: var(--danger-color);
}

.preview-info {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-top: 12px;
  font-size: 12px;
  color: var(--text-secondary);
}

.preview-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 16px;
}

.preview-actions .el-button + .el-button {
  margin-left: 0;
}

@media (max-width: 1000px) {
  .qr-layout {
    grid-template-columns: 1fr;
  }
}
</style>
