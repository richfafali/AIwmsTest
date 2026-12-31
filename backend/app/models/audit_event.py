"""Server-generated audit facts; deliberately no payload or free-text column."""
from sqlalchemy import Column, BigInteger, String, DateTime, func
from ..database import Base
from .scope import ScopedResource
from .test_case import PK


class AuditEvent(ScopedResource, Base):
    __tablename__ = "audit_events"

    id = Column(PK, primary_key=True, autoincrement=True)
    actor_id = Column(BigInteger, nullable=True, index=True)
    action = Column(String(160), nullable=False)
    resource_id = Column(BigInteger, nullable=True)
    result = Column(String(16), nullable=False)
    trace_id = Column(String(32), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now(), index=True)
