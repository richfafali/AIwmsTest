"""Trusted audit atomicity and whitelist tests with an isolated synthetic DB."""
from pathlib import Path
import tempfile
import unittest
import test_application_policy as policy


class TrustedAuditTests(unittest.TestCase):
    def test_request_atomicity_login_whitelist_and_read_roles(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_audit_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child(r'''
import json
import secrets
import socket
from unittest.mock import patch
def deny(*args, **kwargs):
    raise AssertionError("external network forbidden")
socket.socket.connect = deny
socket.socket.connect_ex = deny
socket.create_connection = deny
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models.audit_event import AuditEvent
from app.models.test_case import TestCase
from app.core.access import ResourceGrant
from app.crud.user import create_user
from app.core.security import create_token
from sqlalchemy import event, text
from fastapi.testclient import TestClient
Base.metadata.create_all(engine)
from app.models.scope import Scope, ScopeMembership
with SessionLocal() as fixture_db:
    fixture_db.add(Scope(id=1, name="synthetic-scope"))
    fixture_db.commit()
marker = secrets.token_urlsafe(32)
ids = {}
with SessionLocal() as db:
    for role in ("admin", "test_lead", "tester", "viewer", "unknown"):
        user = create_user(db, "audit-" + role, marker, role=role)
        if role == "admin":
            user.id = 1099511627776  # Synthetic existing BIGINT identity.
            db.commit()
        ids[role] = user.id
        db.add(ScopeMembership(user_id=user.id, scope_id=1, permission="write"))
        db.add(ResourceGrant(user_id=user.id, method="GET", path="/api/audit-events"))
        db.add(ResourceGrant(user_id=user.id, method="POST", path="/api/test-cases"))
    db.commit()
with TestClient(app) as client:
    client.headers["X-Scope-ID"] = "1"
    response = client.post("/api/auth/login", json={"username":"audit-admin", "password":marker})
    assert response.status_code == 200
    login_trace = response.headers["x-trace-id"]
    assert client.post("/api/auth/login", json={"username":marker, "password":marker}).status_code == 401
    assert client.post("/api/auth/login", json={"username":"audit-unknown", "password":marker}).status_code == 401
    for role, uid in ids.items():
        client.headers["Authorization"] = "Bearer " + create_token(uid, "unused")
        response = client.get("/api/audit-events?untrusted=" + marker)
        assert response.status_code == (200 if role in {"admin", "test_lead"} else 403), role
        assert client.post("/api/audit-events", json={"action":marker}).status_code in {403, 405}
        assert client.delete("/api/audit-events").status_code in {403, 405}
    client.headers["Authorization"] = "Bearer " + create_token(ids["tester"], "unused")
    payload = {"title": marker, "wms_module":"入库", "priority":"P2"}
    response = client.post("/api/test-cases?untrusted=" + marker, json=payload)
    assert response.status_code == 200, response.text
    commit_trace = response.headers["x-trace-id"]
    def audit_unavailable(mapper, connection, target):
        raise RuntimeError(marker)
    event.listen(AuditEvent, "before_insert", audit_unavailable)
    response = client.post("/api/test-cases", json=payload)
    assert response.status_code == 500
    assert marker not in response.text
    response = client.post("/api/auth/login", json={"username":"audit-admin", "password":marker})
    assert response.status_code == 500
    assert "token" not in response.json()
    event.remove(AuditEvent, "before_insert", audit_unavailable)
with SessionLocal() as db:
    assert db.query(TestCase).count() == 1  # failed audit rolled back business insert
    rows = db.query(AuditEvent).order_by(AuditEvent.id).all()
    assert len(rows) == 6, [(r.action, r.result) for r in rows]
    assert rows[0].trace_id == login_trace and rows[0].actor_id == ids["admin"]
    assert rows[1].actor_id is None and rows[1].result == "denied"
    assert rows[-1].action == "POST /api/test-cases" and rows[-1].trace_id == commit_trace
    assert [r.action for r in rows[3:5]] == ["GET /api/audit-events"] * 2
    assert marker not in json.dumps([{k:v for k,v in r.__dict__.items() if k != "_sa_instance_state"} for r in rows], default=str)
    rows[0].result = "forged"
    try:
        db.commit()
    except RuntimeError:
        db.rollback()
    else:
        raise AssertionError("ORM audit update allowed")
    db.delete(db.get(AuditEvent, rows[0].id))
    try:
        db.commit()
    except RuntimeError:
        db.rollback()
    else:
        raise AssertionError("ORM audit delete allowed")
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
