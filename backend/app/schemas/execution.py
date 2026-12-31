"""测试执行与缺陷 Schema"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ExecutionUpdate(BaseModel):
    execution_status: str
    actual_result: Optional[str] = None
    remark: Optional[str] = None
    executor: Optional[str] = None
    duration: Optional[int] = 0
    # 失败/阻塞时可附带缺陷信息一并创建
    defect_title: Optional[str] = None
    defect_severity: Optional[str] = "一般"


class BatchExecutionUpdate(BaseModel):
    ids: List[int]
    execution_status: str
    executor: Optional[str] = None


class ExecutionOut(BaseModel):
    id: int
    plan_id: int
    case_id: int
    case_no: Optional[str] = None
    case_title: Optional[str] = None
    wms_module: Optional[str] = None
    priority: Optional[str] = None
    executor: Optional[str] = None
    execution_status: str
    actual_result: Optional[str] = None
    executed_at: Optional[datetime] = None
    duration: int = 0
    remark: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DefectBase(BaseModel):
    title: str
    severity: str = "一般"
    status: str = "新建"
    assignee: Optional[str] = None
    reporter: Optional[str] = "系统"


class DefectCreate(DefectBase):
    execution_id: Optional[int] = None
    case_id: Optional[int] = None


class DefectOut(DefectBase):
    id: int
    defect_no: str
    execution_id: Optional[int] = None
    case_id: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DefectUpdate(BaseModel):
    title: Optional[str] = None
    severity: Optional[str] = None
    status: Optional[str] = None
    assignee: Optional[str] = None
