import http from './http'

export const execApi = {
  list: (params) => http.get('/executions', { params }),
  get: (id) => http.get(`/executions/${id}`),
  update: (id, data) => http.put(`/executions/${id}`, data),
  batchUpdate: (data) => http.post('/executions/batch-update', data),
  addDefect: (id, data) => http.post(`/executions/${id}/defects`, data),
}

export const defectApi = {
  list: (params) => http.get('/defects', { params }),
  update: (id, data) => http.put(`/defects/${id}`, data),
}
