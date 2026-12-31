"""Empty-by-default scope boundaries; migrations never infer memberships."""
from sqlalchemy import Boolean, Column, BigInteger, Integer, String, UniqueConstraint, true, text
from ..database import Base


class ScopedResource:
    # NULL means legacy/unmapped, never global or implicitly visible.
    scope_id = Column(Integer, nullable=True, index=True)


class Scope(Base):
    __tablename__ = "scopes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default=true())


class ScopeMembership(Base):
    __tablename__ = "scope_memberships"
    __table_args__ = (UniqueConstraint("user_id", "scope_id"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False, index=True)
    scope_id = Column(Integer, nullable=False, index=True)
    permission = Column(String(8), nullable=False, default="read", server_default=text("'read'"))
