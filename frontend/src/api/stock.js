import http from './http'

export const stockApi = {
  // 监控列表 + 实时行情（轮询调用，失败不弹提示）
  list: () => http.get('/stocks', { skipErrorHandler: true }),
  search: (keyword) => http.get('/stocks/search', { params: { keyword } }),
  add: (data) => http.post('/stocks', data),
  remove: (id) => http.delete(`/stocks/${id}`),
  // 大盘指数实时行情（轮询调用，失败不弹提示）
  indices: () => http.get('/stocks/indices', { skipErrorHandler: true }),
  // 前复权K线：period = day / week / month
  kline: (symbol, period = 'day', limit = 240) =>
    http.get('/stocks/kline', { params: { symbol, period, limit }, skipErrorHandler: true }),
  // 全市场选股扫描（后端后台任务，前端轮询进度）
  startMarketScan: (force = false) =>
    http.post('/stocks/market-scan/start', null, { params: { force }, skipErrorHandler: true }),
  marketScanStatus: () => http.get('/stocks/market-scan/status', { skipErrorHandler: true }),
  // 主力资金进场榜（特大单 / 大单净流入）
  moneyFlow: (limit = 200, refresh = false) =>
    http.get('/stocks/money-flow', { params: { limit, refresh }, skipErrorHandler: true }),
  // 个股新闻（含当日利好/利空情绪判定）
  news: (symbol, limit = 30, refresh = false) =>
    http.get('/stocks/news', { params: { symbol, limit, refresh }, skipErrorHandler: true }),
  // 资讯及政策：新闻联播/政策/财经资讯 + 板块与个股影响 + AI 产业链热度
  insight: (limit = 60, refresh = false, period = 'day') =>
    http.get('/stocks/insight', { params: { limit, refresh, period }, skipErrorHandler: true }),
}
