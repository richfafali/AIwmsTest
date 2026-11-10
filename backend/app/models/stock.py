"""股票行情监控 ORM 模型"""
from sqlalchemy import Column, Integer, String, DateTime, func, UniqueConstraint
from ..database import Base
from .test_case import PK


class StockWatch(Base):
    """接口调试页底部行情条关注的股票/指数"""
    __tablename__ = "stock_watches"
    __table_args__ = (UniqueConstraint("market", "code", name="uk_stock_market_code"),)

    id = Column(PK, primary_key=True, autoincrement=True)
    market = Column(String(8), nullable=False, default="sh")   # 市场：sh/sz/bj
    code = Column(String(16), nullable=False)                  # 代码：600668
    name = Column(String(64), default="")
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
