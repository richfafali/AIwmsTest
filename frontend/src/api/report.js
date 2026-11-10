import http from './http'

export const reportApi = {
  get: (planId) => http.get(`/reports/plan/${planId}`),
  export: (planId) => http.get(`/reports/plan/${planId}/export`, { responseType: 'blob' }),
}
