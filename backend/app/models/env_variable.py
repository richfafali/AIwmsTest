"""环境变量配置 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource
from .test_case import PK


class EnvVariable(ScopedResource, Base):
    __tablename__ = "env_variables"

    id = Column(PK, primary_key=True, autoincrement=True)
    env_config_id = Column(BigInteger, nullable=True, index=True)  # NULL=全局变量
    var_key = Column(String(64), nullable=False)
    var_value = Column(Text, nullable=False)           # 加密存储（secret 类型）
    var_type = Column(String(16), nullable=False, default="string")   # string/number/boolean/secret
    category = Column(String(32), nullable=False, default="custom")   # auth/api/business/custom
    description = Column(String(255))
    is_encrypted = Column(Integer, default=0)           # 0=明文 1=加密
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
