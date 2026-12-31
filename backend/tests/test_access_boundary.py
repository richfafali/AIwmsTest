"""Synthetic request-boundary acceptance; no existing users or external tasks."""
from pathlib import Path
import tempfile
import unittest
import test_application_policy as policy


class AccessBoundaryTests(unittest.TestCase):
    def test_roles_scopes_disabled_expired_and_revoked(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_access_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child(r'''
import secrets
import socket
import re
from unittest.mock import patch
def deny(*args, **kwargs):
    raise AssertionError("external network forbidden")
socket.socket.connect = deny
socket.socket.connect_ex = deny
socket.create_connection = deny
from app.main import app
from app.database import Base, engine, SessionLocal
from app.core.access import ResourceGrant, role_allows
from app.core.security import create_token
from app.crud.user import create_user
from app.models.user import User
from fastapi.testclient import TestClient
Base.metadata.create_all(engine)
from app.models.scope import Scope, ScopeMembership
with SessionLocal() as fixture_db:
    fixture_db.add(Scope(id=1, name="synthetic-scope"))
    fixture_db.commit()
for role in ("admin", "test_lead", "tester", "viewer", "unknown"):
    assert not role_allows(role, "GET", "/api/test-cases/unreviewed/action")
    assert not role_allows(role, "PATCH", "/api/test-cases/1")
# The checked-in action inventory must match every effective operation. New
# routes need an explicit reviewed entry even while they remain quarantined.
import json
from pathlib import Path
inventory = json.loads(Path("docs/access-matrix.json").read_text())
actual = {(method.upper(), path) for path, operations in app.openapi()["paths"].items()
          for method in operations if method.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}}
assert actual == {(row["method"], row["path"]) for row in inventory}
for row in inventory:
    path = re.sub(r"\{[^}]+\}", "1", row["path"])
    assert row["eligible_roles"] == sorted(role for role in ("admin", "test_lead", "tester", "viewer")
                                         if role_allows(role, row["method"], path))
from fastapi import Depends
from app.core.access import authorize_request
@app.get("/api/test-cases/unreviewed/action", dependencies=[Depends(authorize_request)])
def unreviewed():
    raise AssertionError("undeclared action executed")
password = secrets.token_urlsafe(32)
with SessionLocal() as db:
    ids = {}
    for role in ("admin", "test_lead", "tester", "viewer", "unknown"):
        user = create_user(db, "fixture-" + role, password, role=role)
        ids[role] = user.id
        db.add(ScopeMembership(user_id=user.id, scope_id=1, permission="write"))
        for method, path in (("GET", "/api/test-cases"), ("POST", "/api/test-cases"),
                             ("GET", "/api/test-cases/unreviewed/action"),
                             ("GET", "/api/reports/plan/999"), ("GET", "/api/env-configs"),
                             ("POST", "/api/logs"), ("GET", "/api/api-tasks")):
            db.add(ResourceGrant(user_id=user.id, method=method, path=path))
    db.commit()
with TestClient(app) as client:
    client.headers["X-Scope-ID"] = "1"
    # FastAPI may defer included routes; enumerate the effective OpenAPI paths,
    # not app.routes (which can contain a lazy router instead of its children).
    declared = app.openapi()["paths"]
    assert len(declared) > 100
    checked = 0
    for template, operations in declared.items():
        if template.startswith("/api/") and template not in {"/api/health", "/api/auth/login", "/api/auth/register"}:
            path = re.sub(r"\{[^}]+\}", "1", template)
            for method in operations:
                if method.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                    assert client.request(method, path).status_code == 401, (method, path)
                    checked += 1
    assert checked > 100
    assert client.get("/api/test-cases").status_code == 401
    assert client.post("/api/auth/register", json={"username":"new-user", "password":password}).status_code == 403
    for role, uid in ids.items():
        token = create_token(uid, "fixture-" + role)
        client.headers["Authorization"] = "Bearer " + token
        assert client.get("/api/auth/me").status_code == (403 if role == "unknown" else 200)
        assert client.get("/api/test-cases").status_code == (200 if role in {"admin", "test_lead", "tester"} else 403), role
        assert client.post("/api/test-cases", json={}).status_code == (422 if role in {"admin", "test_lead", "tester"} else 403), role
        assert client.get("/api/env-configs").status_code == (200 if role == "admin" else 403), role
        assert client.get("/api/reports/plan/999").status_code == (403 if role == "unknown" else 404), role
        assert client.get("/api/reports/plan/998").status_code == 403  # cross-resource ID
        assert client.get("/api/api-tasks").status_code == 403
        assert client.get("/api/test-cases/unreviewed/action").status_code == 403
        assert client.post("/api/logs", json={"message":"forged"}).status_code == 403
        # Collections, imports, exports and queries do not inherit item grants.
        assert client.get("/api/test-cases/export").status_code == 403
        assert client.post("/api/test-cases/import").status_code == 403
    uid = ids["tester"]
    token = create_token(uid, "fixture-tester")
    client.headers["Authorization"] = "Bearer " + token
    with SessionLocal() as db:
        db.query(ResourceGrant).filter_by(user_id=uid).delete()
        db.commit()
    assert client.get("/api/test-cases").status_code == 403
    with SessionLocal() as db:
        user = db.get(User, uid)
        user.is_active = False
        db.commit()
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/login", json={"username":"fixture-tester", "password":password}).status_code == 401
    client.headers["Authorization"] = "Bearer " + token + "tampered"
    assert client.get("/api/auth/me").status_code == 401
    with patch("app.core.security.time.time", return_value=1):
        expired = create_token(ids["admin"], "fixture-admin")
    client.headers["Authorization"] = "Bearer " + expired
    assert client.get("/api/auth/me").status_code == 401
    # Current role is read from DB, never trusted from a stale token.
    client.headers["Authorization"] = "Bearer " + create_token(ids["admin"], "fixture-admin")
    with SessionLocal() as db:
        db.get(User, ids["admin"]).role = "viewer"
        db.commit()
    assert client.get("/api/env-configs").status_code == 403
    with SessionLocal() as db:
        db.get(User, ids["admin"]).auth_version += 1
        db.commit()
    assert client.get("/api/auth/me").status_code == 401
    from app.services.scheduler import trigger_task
    try:
        trigger_task(None, None)
    except RuntimeError:
        pass
    else:
        raise AssertionError("unattributed background task was executable")
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
