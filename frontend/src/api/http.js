import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

// 开发环境直接连后端，绕过 Vite proxy 的首次请求 ~2s 冷启动延迟
// 生产环境走 nginx 代理（/api）
const baseURL = import.meta.env.DEV ? 'http://localhost:8181/api' : '/api'

const http = axios.create({
  baseURL,
  timeout: 30000,
})

// 请求拦截：附加 token
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('wms_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  const scopeId = localStorage.getItem('wms_scope_id')
  if (scopeId) config.headers['X-Scope-ID'] = scopeId
  return config
})

http.interceptors.response.use(
  (response) => {
    // 更新最后活跃时间
    localStorage.setItem('wms_last_active', Date.now().toString())

    const res = response.data
    // 文件下载直接返回
    if (response.config.responseType === 'blob') {
      return response
    }
    if (res.code !== undefined && res.code !== 0) {
      if (!response.config.skipErrorHandler) {
        ElMessage.error(res.message || '请求失败')
      }
      return Promise.reject(new Error(res.message || 'Error'))
    }
    return res
  },
  async (error) => {
    let body = error.response?.data
    if (body instanceof Blob && body.type.includes('application/json')) {
      try { body = JSON.parse(await body.text()) } catch { body = null }
    }
    if (error.response && error.response.status === 401) {
      // token 过期或无效，清除并跳转登录
      localStorage.removeItem('wms_token')
      localStorage.removeItem('wms_user')
      const { useAuthStore } = await import('../stores/auth')
      useAuthStore().logout()
      ElMessage.warning('登录已过期，请重新登录')
      router.push('/login')
    } else if (!error.config?.skipErrorHandler) {
      const trace = body?.trace_id ? `（追踪号：${body.trace_id}）` : ''
      ElMessage.error((body?.message || '请求失败，请稍后重试') + trace)
    }
    return Promise.reject(error)
  }
)

export default http
