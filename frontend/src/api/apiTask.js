import http from './http'

export const apiTaskApi = {
  list: (params) => http.get('/api-tasks', { params }),
  get: (id) => http.get(`/api-tasks/${id}`),
  create: (data) => http.post('/api-tasks', data),
  update: (id, data) => http.put(`/api-tasks/${id}`, data),
  delete: (id) => http.delete(`/api-tasks/${id}`),
  run: (id) => http.post(`/api-tasks/${id}/run`),
  toggle: (id) => http.post(`/api-tasks/${id}/toggle`),
}
