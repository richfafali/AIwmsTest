"""测试计划 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Date, DateTime, UniqueConstraint, func
from ..database import Base
from .scope import ScopedResource

PK = BigInteger().with_variant(Integer, "sqlite")


class TestPlan(ScopedResource, Base):
    __tablename__ = "test_plans"

    id = Column(PK, primary_key=True, autoincrement=True)
    plan_no = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    wms_module = Column(String(32))
    version = Column(String(32))
    status = Column(String(16), nullable=False, default="待执行", index=True)
    start_date = Column(Date)
    end_date = Column(Date)
    owner = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TestPlanCase(ScopedResource, Base):
    __tablename__ = "test_plan_cases"
    __table_args__ = (UniqueConstraint("plan_id", "case_id", name="uk_plan_case"),)

    id = Column(PK, primary_key=True, autoincrement=True)
    plan_id = Column(BigInteger, nullable=False)
    case_id = Column(BigInteger, nullable=False)
    assigned_to = Column(String(64))
    created_at = Column(DateTime, server_default=func.now())
