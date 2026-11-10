import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

// 开发环境直接连后端，绕过 Vite proxy 的首次请求 ~2s 冷启动延迟
// 生产环境走 nginx 代理（/api）
const baseURL = import.meta.env.DEV ? 'http://localhost:8000/api' : '/api'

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
  (error) => {
    if (error.response && error.response.status === 401) {
      // token 过期或无效，清除并跳转登录
      localStorage.removeItem('wms_token')
      localStorage.removeItem('wms_user')
      ElMessage.warning('登录已过期，请重新登录')
      router.push('/login')
    } else if (!error.config?.skipErrorHandler) {
      ElMessage.error(error.response?.data?.detail || error.message || '网络异常')
    }
    return Promise.reject(error)
  }
)

export default http
