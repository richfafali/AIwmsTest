"""操作日志 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base

PK = BigInteger().with_variant(Integer, "sqlite")


class OperationLog(Base):
    __tablename__ = "operation_logs"

    id = Column(PK, primary_key=True, autoincrement=True)
    env_key = Column(String(32), index=True)
    env_name = Column(String(64))
    message = Column(Text, nullable=False)
    level = Column(String(16), nullable=False, default="info", index=True)
    task_id = Column(String(32))
    created_at = Column(DateTime, server_default=func.now(), index=True)
