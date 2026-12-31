import http from './http'

export const loadTestApi = {
  start: (data) => http.post('/load-test/start', data),
  detail: (taskId) => http.get(`/load-test/${taskId}`),
  stop: (taskId) => http.post(`/load-test/${taskId}/stop`),
}
