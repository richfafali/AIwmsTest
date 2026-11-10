import http from './http'

export const envConfigApi = {
  list: (params) => http.get('/env-configs', { params }),
  create: (data) => http.post('/env-configs', data),
  update: (id, data) => http.put(`/env-configs/${id}`, data),
  delete: (id) => http.delete(`/env-configs/${id}`),
  testConnection: (data) => http.post('/env-configs/test-connection', data),
  // 环境变量
  listVariables: (envConfigId, params) => http.get(`/env-configs/${envConfigId}/variables`, { params }),
  createVariable: (envConfigId, data) => http.post(`/env-configs/${envConfigId}/variables`, data),
  updateVariable: (varId, data) => http.put(`/env-configs/variables/${varId}`, data),
  deleteVariable: (varId) => http.delete(`/env-configs/variables/${varId}`),
  // 数据库配置
  listDbConfigs: (envConfigId) => http.get(`/env-configs/${envConfigId}/db-configs`),
  createDbConfig: (envConfigId, data) => http.post(`/env-configs/${envConfigId}/db-configs`, data),
  updateDbConfig: (dbId, data) => http.put(`/env-configs/db-configs/${dbId}`, data),
  deleteDbConfig: (dbId) => http.delete(`/env-configs/db-configs/${dbId}`),
  testDbConfigConnection: (data) => http.post('/env-configs/db-configs/test-connection', data),
}
