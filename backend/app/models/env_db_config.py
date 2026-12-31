"""数据库配置 ORM 模型（一个环境配置可挂多条数据库配置）"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource
from .test_case import PK
from ..core.password_storage import StoredPassword


class EnvDbConfig(ScopedResource, Base):
    __tablename__ = "env_db_configs"

    id = Column(PK, primary_key=True, autoincrement=True)
    env_config_id = Column(BigInteger, nullable=False, index=True)  # 关联 env_configs.id
    name = Column(String(64), nullable=False)                       # 数据库名称（标识）
    db_type = Column(String(32), nullable=False, default="mysql")   # 数据库类型
    db_host = Column(String(128))                                   # 主机地址
    db_port = Column(Integer, default=3306)                         # 端口
    db_name = Column(String(64))                                    # 数据库名
    db_user = Column(String(64))                                    # 用户名
    db_password = Column(StoredPassword())                           # 密码
    remark = Column(Text)                                           # 备注
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
