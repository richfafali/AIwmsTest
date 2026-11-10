import http from './http'

export const apiCaseApi = {
  list: (params) => http.get('/api-cases', { params }),
  get: (id) => http.get(`/api-cases/${id}`),
  create: (data) => http.post('/api-cases', data),
  update: (id, data) => http.put(`/api-cases/${id}`, data),
  delete: (id) => http.delete(`/api-cases/${id}`),
  copy: (id) => http.post(`/api-cases/${id}/copy`),
  run: (id, data) => http.post(`/api-cases/${id}/run`, data || {}),
  versions: (id) => http.get(`/api-cases/${id}/versions`),
  datasets: (id) => http.get(`/api-cases/${id}/datasets`),
  addDataset: (id, data) => http.post(`/api-cases/${id}/datasets`, data),
  delDataset: (id, dsId) => http.delete(`/api-cases/${id}/datasets/${dsId}`),
  exportCases: (params) => http.get('/api-cases/export', { params, responseType: 'blob' }),
  importCases: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return http.post('/api-cases/import', fd)
  },
}
