"""业务场景 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, func
from ..database import Base
from .scope import ScopedResource

PK = BigInteger().with_variant(Integer, "sqlite")


class Scenario(ScopedResource, Base):
    __tablename__ = "scenarios"

    id = Column(PK, primary_key=True, autoincrement=True)
    scenario_no = Column(String(32), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    system = Column(String(32), nullable=False, default="WMS", index=True)
    wms_module = Column(String(32), nullable=False, index=True)
    description = Column(Text)
    scenario_type = Column(String(16), default="正向")
    difficulty = Column(String(16), default="中等")
    estimated_duration = Column(Integer, default=0)
    creator = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class ScenarioStep(ScopedResource, Base):
    __tablename__ = "scenario_steps"

    id = Column(PK, primary_key=True, autoincrement=True)
    scenario_id = Column(BigInteger, nullable=False, index=True)
    step_no = Column(Integer, nullable=False, default=1)
    case_id = Column(BigInteger)
    action = Column(Text)
    expected = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
