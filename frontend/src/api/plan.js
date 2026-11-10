import http from './http'

export const planApi = {
  list: (params) => http.get('/test-plans', { params }),
  get: (id) => http.get(`/test-plans/${id}`),
  create: (data) => http.post('/test-plans', data),
  update: (id, data) => http.put(`/test-plans/${id}`, data),
  delete: (id) => http.delete(`/test-plans/${id}`),
  addCases: (id, caseIds) => http.post(`/test-plans/${id}/cases`, { case_ids: caseIds }),
  removeCase: (id, caseId) => http.delete(`/test-plans/${id}/cases/${caseId}`),
  start: (id) => http.post(`/test-plans/${id}/start`),
}
