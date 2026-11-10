import http from './http'

export const omsApi = {
  getToken: (configId) => http.post('/oms/get-token', null, { params: { config_id: configId } }),
  getSalesToken: (configId) => http.post('/oms/get-sales-token', null, { params: { config_id: configId } }),
  importSapInventory: (configId, data) => http.post('/oms/import-sap-inventory', data, { params: { config_id: configId } }),
  querySapAvailable: (configId, data) => http.post('/oms/query-sap-available', data, { params: { config_id: configId } }),
  transferOrder: (configId, data) => http.post('/oms/transfer-order', data, { params: { config_id: configId } }),
  auditSalesOrder: (configId, orderNo) => http.post('/oms/audit-sales-order', { orderNo }, { params: { config_id: configId } }),
  auditDeliveryNotice: (configId, orderNo) => http.post('/oms/audit-delivery-notice', { orderNo }, { params: { config_id: configId } }),
}
