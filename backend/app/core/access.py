"""Explicit action grants plus current roles and SQL resource scopes.

No implicit owner or administrator scope. Existing mappings remain empty until
approved; unreviewed external/background modules remain quarantined.
"""
import json
from pathlib import Path
import re
from fastapi import Depends, HTTPException, Request
from sqlalchemy import Column, BigInteger, String, UniqueConstraint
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
    user_id = Column(BigInteger, nullable=False, index=True)
    method = Column(String(8), nullable=False)
    path = Column(String(512), nullable=False)


ROLES = frozenset({"admin", "test_lead", "tester", "viewer"})
TESTING = frozenset({"admin", "test_lead", "tester"})
# These routes have no asynchronous external execution. Other modules require
# durable initiator identity and execution-time reauthorization before release.
SAFE_GROUPS = frozenset({"test-cases", "scenarios", "test-plans", "executions", "defects", "dashboard"})
APPROVED_OPERATIONS = tuple(
    (item["method"], re.compile("".join(
        r"[0-9]+" if part.startswith("{") else re.escape(part)
        for part in re.split(r"(\{[^}]+\})", item["path"]))))
    for item in json.loads(Path(__file__).with_name("approved_routes.json").read_text())
)


def role_allows(role, method, path):
    if role not in ROLES:
        return False
    # A newly registered route never inherits permissions from a group prefix.
    if not any(method == declared and pattern.fullmatch(path)
               for declared, pattern in APPROVED_OPERATIONS):
        return False
    parts = path.strip("/").split("/")
    if len(parts) < 2 or parts[0] != "api":
        return False
    group = parts[1]
    if group == "reports":
        return method == "GET"
    if group == "audit-events":
        return role in {"admin", "test_lead"} and method == "GET" and path == "/api/audit-events"
    if group == "logs":
        # Legacy logs are client-writable free text, not trusted audit records.
        return False
    if group == "env-configs":
        if (path == "/api/env-configs/metadata" and method in {"GET", "POST"}) or (
            len(parts) == 4 and parts[2].isdecimal() and parts[3] == "metadata" and method == "PUT"
        ):
            return role in {"admin", "test_lead"}
        # The legacy composite DTO remains administrator-only. Leads use the
        # separate strict metadata endpoints above.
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
    if user.role not in ROLES:
        raise HTTPException(status_code=403)
    if path == "/api/auth/me":
        return
    if not role_allows(user.role, request.method, path):
        raise HTTPException(status_code=403)
    if not has_grant(db, user.id, request.method, path):
        raise HTTPException(status_code=403)
    from .scopes import bind_scope
    bind_scope(db, request, user)
    request.state.actor_id = user.id
    from .audit import bind_request
    bind_request(db, request, user.id)
