"""看板 Schema"""
from typing import Optional, List, Any
from pydantic import BaseModel


class OverviewData(BaseModel):
    total_cases: int = 0
    total_plans: int = 0
    total_executions: int = 0
    pass_rate: float = 0.0
    pending_defects: int = 0


class TrendPoint(BaseModel):
    date: str
    value: float = 0.0


class ModuleCoverageItem(BaseModel):
    wms_module: str
    case_count: int = 0
    executed_count: int = 0
    pass_count: int = 0
    pass_rate: float = 0.0


class PriorityItem(BaseModel):
    name: str
    value: int


class DefectTrendPoint(BaseModel):
    date: str
    new_count: int = 0
    fixed_count: int = 0
    closed_count: int = 0
