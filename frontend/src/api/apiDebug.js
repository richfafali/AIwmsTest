import http from './http'

export const apiDebugApi = {
  send: (data) => http.post('/api-debug/send', data),
  preview: (data) => http.post('/api-debug/preview', data),
  varNames: (envConfigId) => http.get('/api-debug/var-names', { params: { env_config_id: envConfigId } }),
  sendUpload: (payload, files) => {
    const fd = new FormData()
    fd.append('payload', JSON.stringify(payload))
    ;(files || []).forEach((f) => fd.append('files', f))
    return http.post('/api-debug/send-upload', fd)
  },
  history: (params) => http.get('/api-debug/history', { params }),
  clearHistory: () => http.delete('/api-debug/history'),
  saveAsCase: (id, data) => http.post(`/api-debug/history/${id}/save-as-case`, data),

  // 接口集合（系统 → 文件夹 → 请求）
  collections: () => http.get('/api-debug/collections'),
  createFolder: (data) => http.post('/api-debug/folders', data),
  updateFolder: (id, data) => http.put(`/api-debug/folders/${id}`, data),
  deleteFolder: (id) => http.delete(`/api-debug/folders/${id}`),
  createRequest: (data) => http.post('/api-debug/requests', data),
  getRequest: (id) => http.get(`/api-debug/requests/${id}`),
  updateRequest: (id, data) => http.put(`/api-debug/requests/${id}`, data),
  deleteRequest: (id) => http.delete(`/api-debug/requests/${id}`),
}
