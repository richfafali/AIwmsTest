"""业务场景 Schema"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ScenarioStepBase(BaseModel):
    step_no: int = 1
    case_id: Optional[int] = None
    action: Optional[str] = None
    expected: Optional[str] = None


class ScenarioStepOut(ScenarioStepBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class ScenarioBase(BaseModel):
    name: str
    system: str = "WMS"
    wms_module: str
    description: Optional[str] = None
    scenario_type: str = "正向"
    difficulty: str = "中等"
    estimated_duration: int = 0
    creator: Optional[str] = "系统"


class ScenarioCreate(ScenarioBase):
    steps: List[ScenarioStepBase] = []


class ScenarioUpdate(ScenarioBase):
    name: Optional[str] = None
    system: Optional[str] = None
    wms_module: Optional[str] = None
    steps: Optional[List[ScenarioStepBase]] = None


class ScenarioOut(ScenarioBase):
    id: int
    scenario_no: str
    steps: List[ScenarioStepOut] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
