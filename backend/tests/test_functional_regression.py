"""Synthetic SQLite compatibility smoke; not a MySQL or authorization acceptance test."""
import tempfile
from pathlib import Path
import unittest
import test_application_policy as policy


class FunctionalRegressionTests(unittest.TestCase):
    def test_login_cases_manual_execution_reports_and_excel_without_network(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child(r'''
import io
import secrets
import socket
def deny(*args, **kwargs):
    raise AssertionError("external network forbidden in regression")
socket.socket.connect = deny
socket.socket.connect_ex = deny
socket.create_connection = deny
from app.main import app
from app.database import Base, engine, SessionLocal
from app.crud.user import create_user
from fastapi.testclient import TestClient
from openpyxl import load_workbook
Base.metadata.create_all(engine)  # Explicit fixture DDL on a new temporary test database only.
password = secrets.token_urlsafe(32)
from app.models.scope import Scope, ScopeMembership
with SessionLocal() as db:
    db.add(Scope(id=1, name="synthetic-scope"))
    user = create_user(db, "synthetic-user", password, "synthetic-user", role="tester")
    db.add(ScopeMembership(user_id=user.id, scope_id=1, permission="write"))
    from app.core.access import ResourceGrant
    # Explicit whole-collection grants on this fresh, single-user fixture only.
    paths = {
        "GET": ["/test-cases", "/test-cases/1", "/test-cases/3", "/test-cases/export", "/executions", "/reports/plan/1", "/reports/plan/1/export", "/reports/plan/999999"],
        "POST": ["/test-cases", "/test-cases/import", "/test-plans", "/test-plans/1/start"],
        "PUT": ["/test-cases/1", "/executions/1"],
        "DELETE": ["/test-cases/3"],
    }
    for method, values in paths.items():
        for path in values:
            db.add(ResourceGrant(user_id=user.id, method=method, path="/api" + path))
    db.commit()
with TestClient(app) as client:
    client.headers["X-Scope-ID"] = "1"
    def data(response):
        assert response.status_code == 200, (response.status_code, response.text)
        body = response.json()
        assert body["code"] == 0, body
        return body["data"]
    assert client.post("/api/auth/login", json={"username":"synthetic-user","password":"wrong"}).status_code == 401 # pragma: allowlist secret -- synthetic login rejection fixture
    login = data(client.post("/api/auth/login", json={"username":"synthetic-user","password":password}))
    client.headers["Authorization"] = "Bearer " + login["token"]
    assert data(client.get("/api/auth/me"))["role"] == "tester"
    assert client.post("/api/test-cases", json={}).status_code == 422
    case = data(client.post("/api/test-cases", json={"title":"=SYNTHETIC_FORMULA()","wms_module":"库存",
        "steps":[{"action":"synthetic action","expected":"synthetic result"}]}))
    case_id = case["id"]
    assert data(client.get(f"/api/test-cases/{case_id}"))["title"] == "=SYNTHETIC_FORMULA()"
    data(client.put(f"/api/test-cases/{case_id}", json={"priority":"P1"}))
    assert data(client.get("/api/test-cases"))["total"] == 1
    exported = client.get("/api/test-cases/export")
    assert exported.status_code == 200
    workbook = load_workbook(io.BytesIO(exported.content), data_only=False)
    assert workbook.active["B2"].data_type == "s"
    assert workbook.active["B2"].value.startswith("'=")
    workbook.close()
    assert client.post("/api/test-cases/import", files={"file":("invalid.txt",b"synthetic")}).status_code == 422
    assert client.post("/api/test-cases/import", files={"file":("invalid.xlsx",b"synthetic")}).status_code == 422
    imported = data(client.post("/api/test-cases/import", files={"file":("cases.xlsx",exported.content)}))
    assert imported["success"] == 1 and imported["failed"] == 0, imported
    plan = data(client.post("/api/test-plans",json={"name":"synthetic-plan","case_ids":[case_id]}))
    plan_id = plan["id"]
    data(client.post(f"/api/test-plans/{plan_id}/start"))
    executions = data(client.get("/api/executions",params={"plan_id":plan_id}))["items"]
    assert len(executions) == 1
    execution_id = executions[0]["id"]
    for status in ("失败", "通过"):
        data(client.put(f"/api/executions/{execution_id}",json={"execution_status":status,"actual_result":"synthetic result"}))
    report = data(client.get(f"/api/reports/plan/{plan_id}"))
    assert report["summary"]["passed"] == 1, report
    report_file = client.get(f"/api/reports/plan/{plan_id}/export")
    assert report_file.status_code == 200
    workbook = load_workbook(io.BytesIO(report_file.content), data_only=False)
    assert workbook["执行明细"]["B2"].data_type == "s"
    workbook.close()
    assert client.get("/api/reports/plan/999999").status_code == 404
    # Separate unused case verifies deletion without affecting report associations.
    unused = data(client.post("/api/test-cases", json={"title":"synthetic-delete","wms_module":"库存"}))
    data(client.delete('/api/test-cases/' + str(unused['id'])))
    assert client.get('/api/test-cases/' + str(unused['id'])).status_code == 404
    # A report-only user can actually view/download their approved report,
    # without gaining access to the related plan, cases or other reports.
    from app.core.security import create_token
    with SessionLocal() as db:
        viewer = create_user(db, "synthetic-viewer", password, role="viewer")
        db.add(ScopeMembership(user_id=viewer.id, scope_id=1, permission="read"))
        viewer_token = create_token(viewer.id, viewer.username)
        for path in ("/api/reports/plan/1", "/api/reports/plan/1/export"):
            db.add(ResourceGrant(user_id=viewer.id, method="GET", path=path))
        db.commit()
    client.headers["Authorization"] = "Bearer " + viewer_token
    assert data(client.get("/api/reports/plan/1"))["summary"]["passed"] == 1
    assert client.get("/api/reports/plan/1/export").status_code == 200
    for path in ("/api/reports/plan/2", "/api/test-plans/1", "/api/test-cases", "/api/logs"):
        assert client.get(path).status_code == 403
engine.dispose()
print("synthetic login/case/manual-execution/report/Excel compatibility smoke passed")
''', APP_ENV="test", DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
