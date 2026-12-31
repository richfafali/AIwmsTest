"""数据库配置 Schema"""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_serializer


class EnvDbConfigBase(BaseModel):
    name: str                       # 数据库名称（标识）
    db_type: str = "mysql"
    db_host: Optional[str] = None
    db_port: Optional[int] = 3306
    db_name: Optional[str] = None
    db_user: Optional[str] = None
    db_password: Optional[str] = None
    remark: Optional[str] = None


class EnvDbConfigCreate(EnvDbConfigBase):
    pass


class EnvDbConfigUpdate(BaseModel):
    name: Optional[str] = None
    db_type: Optional[str] = None
    db_host: Optional[str] = None
    db_port: Optional[int] = None
    db_name: Optional[str] = None
    db_user: Optional[str] = None
    db_password: Optional[str] = None
    remark: Optional[str] = None


class EnvDbConfigOut(EnvDbConfigBase):
    id: int
    env_config_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @field_serializer("db_password")
    def mask_password(self, value):
        return "******"
