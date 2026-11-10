import http from './http'

export const scenarioApi = {
  list: (params) => http.get('/scenarios', { params }),
  get: (id) => http.get(`/scenarios/${id}`),
  create: (data) => http.post('/scenarios', data),
  update: (id, data) => http.put(`/scenarios/${id}`, data),
  delete: (id) => http.delete(`/scenarios/${id}`),
  previewCases: (id) => http.get(`/scenarios/${id}/preview-cases`),
}
