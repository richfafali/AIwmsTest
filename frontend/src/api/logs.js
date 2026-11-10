import http from './http'

// 操作日志接口频繁调用，失败时静默处理，不弹全局错误提示
const silent = { skipErrorHandler: true }

export const logsApi = {
  list: (params = {}) => http.get('/logs', { params, ...silent }),
  create: (data) => http.post('/logs', data, silent),
  // 批量写入：多条日志合并为一次请求，减少写库次数
  bulk: (items) => http.post('/logs/bulk', { items }, silent),
  clear: (params = {}) => http.delete('/logs', { params, ...silent }),
}
