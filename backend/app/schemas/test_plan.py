"""测试计划 Schema"""
from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict


class TestPlanBase(BaseModel):
    name: str
    wms_module: Optional[str] = None
    version: Optional[str] = None
    status: str = "待执行"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    owner: Optional[str] = "系统"


class TestPlanCreate(TestPlanBase):
    case_ids: List[int] = []


class TestPlanUpdate(TestPlanBase):
    name: Optional[str] = None
    status: Optional[str] = None


class TestPlanOut(TestPlanBase):
    id: int
    plan_no: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class PlanCaseAssign(BaseModel):
    case_ids: List[int] = []
