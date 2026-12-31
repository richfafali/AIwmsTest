"""环境配置 Schema"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_serializer


class EnvConfigBase(BaseModel):
    name: str
    category: str                  # 本系统 / WMS / SRM
    site: Optional[str] = None     # 东莞 / 苏州
    system_type: Optional[str] = None  # FA / 型材
    env_type: str                  # STG / UAT
    base_url: Optional[str] = None  # 接口前置URL
    db_type: str = "mysql"          # 数据库类型
    db_host: str
    db_port: int = 3306
    db_name: str
    db_user: str
    db_password: str
    status: str = "启用"
    remark: Optional[str] = None


class EnvConfigCreate(EnvConfigBase):
    pass


class EnvConfigUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    site: Optional[str] = None
    system_type: Optional[str] = None
    env_type: Optional[str] = None
    base_url: Optional[str] = None
    db_type: Optional[str] = None
    db_host: Optional[str] = None
    db_port: Optional[int] = None
    db_name: Optional[str] = None
    db_user: Optional[str] = None
    db_password: Optional[str] = None
    status: Optional[str] = None
    remark: Optional[str] = None


class EnvConfigOut(EnvConfigBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("db_password")
    def mask_password(self, value):
        return "******"
