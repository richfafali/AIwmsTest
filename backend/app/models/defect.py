"""缺陷 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource

PK = BigInteger().with_variant(Integer, "sqlite")


class Defect(ScopedResource, Base):
    __tablename__ = "defects"

    id = Column(PK, primary_key=True, autoincrement=True)
    defect_no = Column(String(32), unique=True, nullable=False)
    execution_id = Column(BigInteger)
    case_id = Column(BigInteger)
    source_type = Column(String(16), default="manual")   # manual / api
    api_case_id = Column(BigInteger)
    api_flow_id = Column(BigInteger)
    api_run_step_id = Column(BigInteger)
    title = Column(String(255), nullable=False)
    severity = Column(String(16), default="一般", index=True)
    status = Column(String(16), nullable=False, default="新建", index=True)
    reporter = Column(String(64), default="系统")
    assignee = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
