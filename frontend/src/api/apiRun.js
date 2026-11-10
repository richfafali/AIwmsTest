import http from './http'

export const apiRunApi = {
  list: (params) => http.get('/api-runs', { params }),
  get: (id) => http.get(`/api-runs/${id}`),
  steps: (id) => http.get(`/api-runs/${id}/steps`),
  createDefect: (id, data) => http.post(`/api-runs/${id}/defect`, data),
  exportRun: (id, format) => http.get('/api-runs/export', { params: { id, format }, responseType: 'blob' }),
}
