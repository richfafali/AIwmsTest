"""测试用例 Schema"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class StepBase(BaseModel):
    step_no: int = 1
    action: str
    expected: Optional[str] = None
    test_data: Optional[str] = None


class StepOut(StepBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class TestCaseBase(BaseModel):
    title: str
    wms_module: str
    sub_module: Optional[str] = None
    case_type: str = "功能"
    priority: str = "P2"
    pre_condition: Optional[str] = None
    expected_result: Optional[str] = None
    status: str = "已发布"
    tags: Optional[List[str]] = None
    creator: Optional[str] = "系统"


class TestCaseCreate(TestCaseBase):
    steps: List[StepBase] = []


class TestCaseUpdate(TestCaseBase):
    title: Optional[str] = None
    wms_module: Optional[str] = None
    steps: Optional[List[StepBase]] = None


class TestCaseOut(TestCaseBase):
    id: int
    case_no: str
    steps: List[StepOut] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
