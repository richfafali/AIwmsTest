"""测试执行记录 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource

PK = BigInteger().with_variant(Integer, "sqlite")


class TestExecution(ScopedResource, Base):
    __tablename__ = "test_executions"

    id = Column(PK, primary_key=True, autoincrement=True)
    plan_id = Column(BigInteger, nullable=False, index=True)
    case_id = Column(BigInteger, nullable=False, index=True)
    executor = Column(String(64))
    execution_status = Column(String(16), nullable=False, default="未执行", index=True)
    actual_result = Column(Text)
    executed_at = Column(DateTime)
    duration = Column(Integer, default=0)
    remark = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
