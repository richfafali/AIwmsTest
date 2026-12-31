"""环境变量 Schema"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class EnvVariableBase(BaseModel):
    var_key: str
    var_value: str
    var_type: str = "string"            # string/number/boolean/secret
    category: str = "custom"            # auth/api/business/custom
    description: Optional[str] = None


class EnvVariableCreate(EnvVariableBase):
    env_config_id: Optional[int] = None


class EnvVariableUpdate(BaseModel):
    var_key: Optional[str] = None
    var_value: Optional[str] = None
    var_type: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None


class EnvVariableOut(BaseModel):
    id: int
    env_config_id: Optional[int] = None
    var_key: str
    var_value: str                      # secret 类型返回 ******
    var_type: str
    category: str
    description: Optional[str] = None
    is_encrypted: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
