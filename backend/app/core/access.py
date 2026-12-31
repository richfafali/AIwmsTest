"""Conservative request boundary pending approval of project/team scopes.

Exact HTTP method + canonical path grants authorize the entire response/action,
including collection contents. No implicit owner, role or administrator scope.
Unreviewed external/background modules stay quarantined even with a grant.
"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy import Column, Integer, String, UniqueConstraint
from sqlalchemy.orm import Session

from ..database import Base
from ..deps import get_db
from ..api.auth import get_current_user
from ..models.user import User
from ..models.test_case import PK


class ResourceGrant(Base):
    __tablename__ = "resource_grants"
    __table_args__ = (UniqueConstraint("user_id", "method", "path"),)
    id = Column(PK, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    method = Column(String(8), nullable=False)
    path = Column(String(512), nullable=False)


ROLES = frozenset({"admin", "test_lead", "tester", "viewer"})
TESTING = frozenset({"admin", "test_lead", "tester"})
# These routes have no asynchronous external execution. Other modules require
# durable initiator identity and execution-time reauthorization before release.
SAFE_GROUPS = frozenset({"test-cases", "scenarios", "test-plans", "executions", "defects", "dashboard"})


def role_allows(role, method, path):
    if role not in ROLES:
        return False
    parts = path.strip("/").split("/")
    if len(parts) < 2 or parts[0] != "api":
        return False
    group = parts[1]
    if group == "reports":
        return method == "GET"
    if group == "logs":
        # Legacy logs are client-writable free text, not trusted audit records.
        return False
    if group == "env-configs":
        # Metadata and secrets still share payloads. Fail closed for lead until
        # field-level separation is implemented and reviewed.
        return role == "admin" and not path.endswith("/test-connection")
    return group in SAFE_GROUPS and role in TESTING


def has_grant(db, user_id, method, path):
    return db.query(ResourceGrant.id).filter_by(
        user_id=user_id, method=method, path=path).first() is not None


async def authorize_request(request: Request, db: Session = Depends(get_db)):
    path = request.url.path
    if path in {"/api/auth/login", "/api/auth/register"}:
        return
    # Resolve manually so public login does not open/query a database via auth.
    from fastapi.security import HTTPBearer
    credentials = await HTTPBearer(auto_error=False)(request)
    user = await get_current_user(credentials, db)
    if path == "/api/auth/me":
        return
    if not role_allows(user.role, request.method, path):
        raise HTTPException(status_code=403)
    if not has_grant(db, user.id, request.method, path):
        raise HTTPException(status_code=403)
    request.state.actor_id = user.id
