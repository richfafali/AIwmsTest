"""测试用例 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, Text, DateTime, JSON, func
from ..database import Base
from .scope import ScopedResource

PK = BigInteger().with_variant(Integer, "sqlite")


class TestCase(ScopedResource, Base):
    __tablename__ = "test_cases"

    id = Column(PK, primary_key=True, autoincrement=True)
    case_no = Column(String(32), unique=True, nullable=False)
    title = Column(String(255), nullable=False)
    wms_module = Column(String(32), nullable=False, index=True)
    sub_module = Column(String(64))
    case_type = Column(String(16), default="功能")
    priority = Column(String(4), nullable=False, default="P2", index=True)
    pre_condition = Column(Text)
    expected_result = Column(Text)
    status = Column(String(16), nullable=False, default="已发布", index=True)
    tags = Column(JSON)
    creator = Column(String(64), default="系统")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TestStep(ScopedResource, Base):
    __tablename__ = "test_steps"

    id = Column(PK, primary_key=True, autoincrement=True)
    case_id = Column(BigInteger, nullable=False, index=True)
    step_no = Column(Integer, nullable=False, default=1)
    action = Column(Text, nullable=False)
    expected = Column(Text)
    test_data = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
