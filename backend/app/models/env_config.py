"""环境配置 ORM 模型"""
from sqlalchemy import Column, String, Integer, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource
from .test_case import PK
from ..core.password_storage import StoredPassword


class EnvConfig(ScopedResource, Base):
    __tablename__ = "env_configs"

    id = Column(PK, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False, index=True)          # 环境名称
    category = Column(String(16), nullable=False, index=True)      # 本系统 / WMS / SRM
    site = Column(String(16))                                       # 东莞 / 苏州（本系统为空）
    system_type = Column(String(16))                                # FA / 型材（本系统为空）
    env_type = Column(String(16), nullable=False, index=True)       # STG / UAT
    base_url = Column(String(255))                                   # 接口前置URL
    db_type = Column(String(32), nullable=False, default="mysql")   # 数据库类型
    db_host = Column(String(128), nullable=False)
    db_port = Column(Integer, nullable=False, default=3306)
    db_name = Column(String(64), nullable=False)
    db_user = Column(String(64), nullable=False)
    db_password = Column(StoredPassword(), nullable=False)
    status = Column(String(16), nullable=False, default="启用", index=True)  # 启用 / 禁用
    remark = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
