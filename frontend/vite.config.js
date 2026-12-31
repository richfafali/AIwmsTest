import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5151,
    host: '0.0.0.0',
    proxy: {
      '/api': {
        target: 'http://localhost:8181',
        changeOrigin: true,
      },
    },
  },
  build: {
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        // 拆包：避免 element-plus / echarts 与业务代码打进同一大 chunk 影响加载速度
        manualChunks(id) {
          if (!id.includes('/node_modules/')) return
          if (/\/node_modules\/(element-plus|@element-plus)\//.test(id)) return 'vendor-element'
          if (/\/node_modules\/(echarts|zrender)\//.test(id)) return 'vendor-echarts'
          if (/\/node_modules\/(@vue|vue|vue-router|pinia)\//.test(id)) return 'vendor-vue'
        },
      },
    },
  },
})
