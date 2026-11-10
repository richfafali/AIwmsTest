import http from './http'

export const apiFlowApi = {
  list: (params) => http.get('/api-flows', { params }),
  get: (id) => http.get(`/api-flows/${id}`),
  create: (data) => http.post('/api-flows', data),
  update: (id, data) => http.put(`/api-flows/${id}`, data),
  delete: (id) => http.delete(`/api-flows/${id}`),
  copy: (id) => http.post(`/api-flows/${id}/copy`),
  steps: (id) => http.get(`/api-flows/${id}/steps`),
  run: (id, data) => http.post(`/api-flows/${id}/run`, data || {}),
}
