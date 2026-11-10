"""接口自动化 Schema"""
from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel


# ============ 接口用例 ============

class ApiCaseBase(BaseModel):
    name: str
    system_name: str = "OMS"
    module: Optional[str] = None
    priority: str = "P2"
    status: str = "已生效"
    method: str = "GET"
    url: str
    headers: Optional[Any] = None
    params: Optional[Any] = None
    body_type: str = "json"
    body: Optional[str] = None
    form_data: Optional[Any] = None
    file_field: Optional[str] = None
    assert_rules: Optional[Any] = None
    pre_condition: Optional[str] = None
    post_action: Optional[str] = None
    pre_script: Optional[str] = None
    post_script: Optional[str] = None
    extract_rules: Optional[Any] = None
    env_config_id: Optional[int] = None
    tags: Optional[Any] = None
    creator: Optional[str] = "系统"
    updater: Optional[str] = None


class ApiCaseCreate(ApiCaseBase):
    pass


class ApiCaseUpdate(BaseModel):
    name: Optional[str] = None
    system_name: Optional[str] = None
    module: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    method: Optional[str] = None
    url: Optional[str] = None
    headers: Optional[Any] = None
    params: Optional[Any] = None
    body_type: Optional[str] = None
    body: Optional[str] = None
    form_data: Optional[Any] = None
    file_field: Optional[str] = None
    assert_rules: Optional[Any] = None
    pre_condition: Optional[str] = None
    post_action: Optional[str] = None
    pre_script: Optional[str] = None
    post_script: Optional[str] = None
    extract_rules: Optional[Any] = None
    env_config_id: Optional[int] = None
    tags: Optional[Any] = None
    updater: Optional[str] = None


# ============ 数据集 ============

class ApiDatasetCreate(BaseModel):
    name: Optional[str] = None
    rows: Optional[Any] = None


# ============ 接口场景 ============

class ApiFlowStepIn(BaseModel):
    step_no: int = 1
    api_case_id: Optional[int] = None
    name: Optional[str] = None
    enabled: int = 1
    condition: Optional[str] = None
    loop_count: int = 1
    skip_on_fail: int = 0
    force_pass: int = 0
    extract_rules: Optional[Any] = None
    assert_override: Optional[Any] = None
    retry_count: int = 0
    retry_interval: int = 0
    on_fail: str = "stop"


class ApiFlowBase(BaseModel):
    name: str
    system_name: str = "OMS"
    module: Optional[str] = None
    description: Optional[str] = None
    env_config_id: Optional[int] = None
    scenario_id: Optional[int] = None
    status: str = "已生效"
    fail_strategy: str = "stop"
    creator: Optional[str] = "系统"
    steps: Optional[List[ApiFlowStepIn]] = None


class ApiFlowCreate(ApiFlowBase):
    pass


class ApiFlowUpdate(ApiFlowBase):
    name: Optional[str] = None


# ============ 定时任务 ============

class ApiTaskCreate(BaseModel):
    name: str
    target_type: str = "flow"
    target_ids: Optional[Any] = None
    env_config_id: Optional[int] = None
    trigger_type: str = "manual"
    cron_expr: Optional[str] = None
    enabled: int = 1
    notify: Optional[Any] = None
    owner: Optional[str] = None


class ApiTaskUpdate(ApiTaskCreate):
    name: Optional[str] = None
