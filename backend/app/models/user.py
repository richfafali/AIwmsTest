"""用户 ORM 模型"""
from sqlalchemy import Column, BigInteger, Integer, String, DateTime, Boolean, func, true, text
from ..database import Base
from .test_case import PK


class User(Base):
    __tablename__ = "users"

    id = Column(PK, primary_key=True, autoincrement=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(64))
    role = Column(String(16), default="tester")  # admin / test_lead / tester / viewer
    is_active = Column(Boolean, nullable=False, default=True, server_default=true())
    auth_version = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = Column(DateTime, server_default=func.now())
