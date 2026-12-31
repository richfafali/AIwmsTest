"""Metadata reads and writes must never touch database secrets."""
from pathlib import Path
import tempfile
import unittest
import test_application_policy as policy


class EnvironmentMetadataTests(unittest.TestCase):
    def test_four_roles_strict_payload_and_no_secret_read(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_metadata_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child(r'''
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
from sqlalchemy import text
from fastapi.testclient import TestClient
Base.metadata.create_all(engine)
from app.models.scope import Scope, ScopeMembership
with SessionLocal() as fixture_db:
    fixture_db.add(Scope(id=1, name="synthetic-scope"))
    fixture_db.commit()
marker = secrets.token_urlsafe(32)
tokens = {}
with SessionLocal() as db:
    # Deliberately unreadable legacy cipher proves the metadata path does not
    # instantiate an ORM entity that would decrypt the password column.
    db.execute(text("""INSERT INTO env_configs
       (id,name,category,env_type,db_type,db_host,db_port,db_name,db_user,db_password,status,scope_id)
       VALUES (1,'fixture','WMS','STG','mysql',:marker,3306,:marker,:marker,'enc:broken','禁用',1)"""), {'marker':marker})
    for role in ('admin','test_lead','tester','viewer','unknown'):
        user = create_user(db, 'metadata-' + role, marker, role=role)
        db.add(ScopeMembership(user_id=user.id, scope_id=1, permission="write"))
        tokens[role] = create_token(user.id, 'unused')
        for method,path in (('GET','/api/env-configs/metadata'),('POST','/api/env-configs/metadata'),
                            ('PUT','/api/env-configs/1/metadata'),('GET','/api/env-configs'),
                            ('GET','/api/env-configs/1/variables')):
            db.add(ResourceGrant(user_id=user.id,method=method,path=path))
    db.commit()
with TestClient(app) as client:
    client.headers["X-Scope-ID"] = "1"
    for role, token in tokens.items():
        client.headers['Authorization'] = 'Bearer ' + token
        allowed = role in {'admin','test_lead'}
        response = client.get('/api/env-configs/metadata')
        assert response.status_code == (200 if allowed else 403), role
        assert marker not in response.text and 'db_password' not in response.text
        assert client.put('/api/env-configs/1/metadata',json={'name':'safe-edit'}).status_code == (200 if allowed else 403)
        assert client.post('/api/env-configs/metadata',json={'name':'safe-new','category':'WMS','env_type':'STG'}).status_code == (200 if allowed else 403)
        if allowed:
            for key in ('db_password','db_user','db_host','db_name','base_url','remark','variables','is_secret'):
                for value in (marker, None, ''):
                    response = client.put('/api/env-configs/1/metadata',json={key:value})
                    assert response.status_code == 422, (role,key)
                    assert marker not in response.text
            assert client.put('/api/env-configs/1/metadata',json={'name':None}).status_code == 422
            assert client.put('/api/env-configs/1/metadata',json={'name':'x'*65}).status_code == 422
        if role != 'admin':
            assert client.get('/api/env-configs').status_code == 403
            assert client.get('/api/env-configs/1/variables').status_code == 403
    client.headers['Authorization'] = 'Bearer ' + tokens['test_lead']
    assert client.put('/api/env-configs/2/metadata',json={'name':'ungranted'}).status_code == 403
with engine.connect() as connection:
    row = connection.execute(text('SELECT db_password,db_host,db_name,db_user FROM env_configs WHERE id=1')).one()
    assert row == ('enc:broken',marker,marker,marker)
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
