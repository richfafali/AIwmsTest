import http from './http'

export const caseApi = {
  list: (params) => http.get('/test-cases', { params }),
  get: (id) => http.get(`/test-cases/${id}`),
  create: (data) => http.post('/test-cases', data),
  update: (id, data) => http.put(`/test-cases/${id}`, data),
  delete: (id) => http.delete(`/test-cases/${id}`),
  exportCases: (params) => http.get('/test-cases/export', { params, responseType: 'blob' }),
  importCases: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.post('/test-cases/import', formData)
  },
}
