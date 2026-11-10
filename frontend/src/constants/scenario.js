// 业务场景库：所属系统及其细分模块（前端筛选/表单共用）
export const SCENARIO_SYSTEMS = [
  { label: 'OMS', modules: ['订单管理', '派单管理', '储运管理', '通用'] },
  { label: '特服', modules: ['订单来源', '订单管理', '比亚迪订单管理', '通用'] },
  { label: '非标派单', modules: ['订单管理', '派单管理', '储运管理', '通用'] },
  { label: 'WMS', modules: ['入库', '出库', '盘点', '调拨', '库存'] },
  { label: 'SRM', modules: ['供应商管理', '采购管理', '收货对账', '通用'] },
]

export const SCENARIO_SYSTEM_LABELS = SCENARIO_SYSTEMS.map(s => s.label)

// 取某系统下的模块列表
export const modulesOfSystem = (system) => {
  const hit = SCENARIO_SYSTEMS.find(s => s.label === system)
  return hit ? hit.modules : []
}

// 所有系统的模块去重合集
export const ALL_SCENARIO_MODULES = Array.from(new Set(SCENARIO_SYSTEMS.flatMap(s => s.modules)))
