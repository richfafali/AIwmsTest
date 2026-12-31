"""Scope allow/deny, SQL pagination and atomic cross-reference regression."""
from pathlib import Path
import tempfile
import unittest
import test_application_policy as policy


class ResourceScopeTests(unittest.TestCase):
    def test_roles_collections_parent_batch_reports_and_membership_revocation(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_scopes_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child(r'''
import io
import secrets
import socket
def deny(*args, **kwargs):
    raise AssertionError("external network forbidden")
socket.socket.connect = deny
socket.socket.connect_ex = deny
socket.create_connection = deny
from app.main import app
from app.database import Base, engine, SessionLocal
from app.core.access import ResourceGrant
from app.core.security import create_token
from app.crud.user import create_user
from app.models.scope import Scope, ScopeMembership
from app.models.test_case import TestCase
from app.models.scenario import Scenario
from app.models.test_plan import TestPlan
from app.models.execution import TestExecution
from app.models.audit_event import AuditEvent
from sqlalchemy import text
from fastapi.testclient import TestClient
from openpyxl import load_workbook
Base.metadata.create_all(engine)
marker = secrets.token_hex(16)
password = secrets.token_urlsafe(32)
ids, tokens = {}, {}
grants = [('GET','/api/test-cases'),('POST','/api/test-cases'),('GET','/api/test-cases/export'),
          ('GET','/api/test-cases/1'),('GET','/api/test-cases/2'),('PUT','/api/test-cases/1'),
          ('PUT','/api/test-cases/2'),('POST','/api/test-plans'),('GET','/api/test-plans'),
          ('POST','/api/test-plans/1/cases'),('POST','/api/scenarios'),
          ('GET','/api/executions'),('POST','/api/executions/batch-update'),
          ('GET','/api/reports/plan/1'),('GET','/api/reports/plan/2'),
          ('GET','/api/reports/plan/1/export'),('GET','/api/reports/plan/2/export'),
          ('GET','/api/audit-events'),('GET','/api/env-configs/metadata')]
with SessionLocal() as db:
    db.add_all([Scope(id=1,name='scope-one'),Scope(id=2,name='scope-two')])
    db.commit()
    for role in ('admin','test_lead','tester','viewer','unknown','other','readonly'):
        effective_role = 'tester' if role in {'other','readonly'} else role
        user = create_user(db, 'scoped-' + role, password, role=effective_role)
        ids[role] = user.id
        tokens[role] = create_token(user.id,'unused')
        db.add(ScopeMembership(user_id=user.id,scope_id=2 if role=='other' else 1,
                               permission='read' if role in {'viewer','readonly'} else 'write'))
        for method,path in grants:
            db.add(ResourceGrant(user_id=user.id,method=method,path=path))
    db.add_all([TestCase(id=1,case_no='TC-ONE',title='own-case',wms_module='库存',scope_id=1),
                TestCase(id=2,case_no='TC-TWO',title=marker,wms_module='库存',scope_id=2),
                TestCase(id=3,case_no='TC-UNMAPPED',title=marker,wms_module='库存'),
                TestPlan(id=1,plan_no='PL-ONE',name='own-plan',scope_id=1),
                TestPlan(id=2,plan_no='PL-TWO',name=marker,scope_id=2),
                TestExecution(id=1,plan_id=1,case_id=1,scope_id=1),
                TestExecution(id=2,plan_id=2,case_id=2,scope_id=2),
                # Deliberately inconsistent legacy association must not leak.
                TestExecution(id=3,plan_id=1,case_id=2,scope_id=1),
                AuditEvent(actor_id=ids['other'],action=marker,result='committed',trace_id='synthetic',scope_id=2)])
    db.commit()
with TestClient(app) as client:
    for role in ('admin','test_lead','tester','viewer','unknown'):
        client.headers['Authorization'] = 'Bearer ' + tokens[role]
        client.headers['X-Scope-ID'] = '1'
        allowed = role in {'admin','test_lead','tester'}
        response = client.get('/api/test-cases',params={'page':1,'size':1})
        assert response.status_code == (200 if allowed else 403), (role,response.text)
        if allowed:
            assert response.json()['data']['total'] == 1
            assert response.json()['data']['items'][0]['id'] == 1
            assert client.get('/api/test-cases',params={'page':2,'size':1}).json()['data']['items'] == []
        assert marker not in response.text
        assert client.get('/api/test-cases/2').status_code == (404 if allowed else 403)
        response = client.get('/api/reports/plan/1')
        assert response.status_code == (403 if role=='unknown' else 200)
        assert marker not in response.text
        if role != 'unknown':
            assert response.json()['data']['summary']['total'] == 1
            assert client.get('/api/reports/plan/2').status_code == 404
            assert client.get('/api/reports/plan/2/export').status_code == 404
        response = client.get('/api/audit-events')
        assert response.status_code == (200 if role in {'admin','test_lead'} else 403)
        assert marker not in response.text
        response = client.get('/api/test-cases/export')
        if allowed:
            assert response.status_code == 200
            book = load_workbook(io.BytesIO(response.content),read_only=True)
            assert marker not in str(list(book.active.values))
            book.close()
        else:
            assert response.status_code == 403
    client.headers['Authorization'] = 'Bearer ' + tokens['admin']
    for value in ('2','0','-1','abc','1,2','1 ','999999999999'):
        client.headers['X-Scope-ID'] = value
        assert client.get('/api/test-cases').status_code == 403
    del client.headers['X-Scope-ID']
    assert client.get('/api/test-cases').status_code == 403
    client.headers['X-Scope-ID'] = '1'
    for role in ('admin','test_lead','tester'):
        client.headers['Authorization'] = 'Bearer ' + tokens[role]
        # All-or-nothing rejection of a mixed-scope batch and parent payload.
        assert client.post('/api/executions/batch-update',json={'ids':[1,2],'execution_status':'通过'}).status_code == 404
        assert client.post('/api/test-plans',json={'name':'rejected','case_ids':[1,2]}).status_code == 404
        assert client.post('/api/test-plans/1/cases',json={'case_ids':[2]}).status_code == 404
        assert client.post('/api/scenarios',json={'name':'rejected','wms_module':'库存','steps':[{'case_id':2,'action':'safe'}]}).status_code == 404
        assert client.put('/api/test-cases/2',json={'title':'rejected'}).status_code == 404
    with SessionLocal() as db:
        assert db.query(TestPlan).count() == 2
        assert db.query(Scenario).count() == 0
        assert db.get(TestExecution,1).execution_status == '未执行'
    # A read membership never authorizes mutation, even for an execution role.
    client.headers['Authorization'] = 'Bearer ' + tokens['readonly']
    assert client.get('/api/test-cases').status_code == 200
    assert client.post('/api/test-cases',json={'title':'rejected','wms_module':'库存'}).status_code == 403
    # Scope changes are effective on the next request with the same token.
    client.headers['Authorization'] = 'Bearer ' + tokens['tester']
    with SessionLocal() as db:
        db.query(ScopeMembership).filter_by(user_id=ids['tester']).delete()
        db.commit()
    assert client.get('/api/test-cases').status_code == 403
    client.headers['Authorization'] = 'Bearer ' + tokens['other']
    client.headers['X-Scope-ID'] = '2'
    response = client.get('/api/test-cases')
    assert response.status_code == 200 and response.json()['data']['total'] == 1
    assert response.json()['data']['items'][0]['id'] == 2
    assert client.get('/api/test-cases/1').status_code == 404
    # New root and children inherit only the selected, authorized scope.
    response = client.post('/api/test-cases',json={'title':'new-own','wms_module':'库存','steps':[{'action':'safe','expected':'safe'}]})
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        assert db.get(TestCase,response.json()['data']['id']).scope_id == 2
        db.get(Scope,2).is_active = False
        db.commit()
    assert client.get('/api/test-cases').status_code == 403
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
