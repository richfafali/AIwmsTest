import http from './http'

export const dashboardApi = {
  overview: () => http.get('/dashboard/overview'),
  executionProgress: (planId) => http.get('/dashboard/execution-progress', { params: { plan_id: planId } }),
  passRateTrend: (days = 30) => http.get('/dashboard/pass-rate-trend', { params: { days } }),
  moduleCoverage: () => http.get('/dashboard/module-coverage'),
  defectTrend: (days = 30) => http.get('/dashboard/defect-trend', { params: { days } }),
  priorityDistribution: () => http.get('/dashboard/priority-distribution'),
}
