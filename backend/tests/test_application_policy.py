"""Subprocess tests isolate configuration imports and never use a real database."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest
from cryptography.fernet import Fernet

BACKEND = Path(__file__).resolve().parents[1]


class ApplicationPolicyTests(unittest.TestCase):
    def run_child(self, script, **changes):
        env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": os.environ.get("PYTHONPATH", ""),
               "APP_ENV": "production", "SECRET_KEY": secrets.token_urlsafe(48),
               "DB_URL": "mysql+pymysql://runtime:synthetic-only@db/synthetic_test", # pragma: allowlist secret -- synthetic negative-test fixture
               "CORS_ORIGINS": '["https://app.example.test"]'}
        env["DATA_KEYRING"] = json.dumps({"synthetic": Fernet.generate_key().decode()})
        env["DATA_ACTIVE_KID"] = "synthetic"
        env.update(changes)
        return subprocess.run([sys.executable, "-c", script], env=env,
                              cwd=BACKEND, capture_output=True, text=True, timeout=15)

    def test_invalid_configuration_exits_before_database_or_scheduler_import(self):
        script = '''
import sys
from app.startup_policy import ConfigurationError
try:
    import app.main
except ConfigurationError as exc:
    assert "app.database" not in sys.modules
    assert "app.services.scheduler" not in sys.modules
    print(str(exc))
    sys.exit(23)
sys.exit(99)
'''
        for changes in ({"APP_ENV": ""}, {"DB_URL": ""}, {"SECRET_KEY": "synthetic-private-marker"}, # pragma: allowlist secret -- synthetic negative-test fixture
                        {"AUTO_INIT": "true"}, {"APP_PORT": "synthetic-private-marker"},
                        {"DATA_KEYRING": ""}, {"DATA_ACTIVE_KID": "missing"},
                        {"CORS_ORIGINS": '["*"]'}, {"SECRET_KEY_FILE": "/synthetic-private-marker"}):
            with self.subTest(fields=list(changes)):
                result = self.run_child(script, **changes)
                self.assertEqual(result.returncode, 23, result.stderr)
                self.assertNotIn("synthetic-private-marker", result.stdout + result.stderr)

    def test_production_no_initialization_no_scheduler_docs_or_untrusted_cors(self):
        result = self.run_child('''
from unittest.mock import patch
import socket
def deny(*args, **kwargs):
    raise AssertionError("network forbidden")
socket.socket.connect = deny
from app.main import app
from fastapi.testclient import TestClient
with patch("app.main.init_and_seed") as init, patch("app.main.start_scheduler") as scheduler, patch("app.main.require_schema_head") as schema:
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404
        for origin, allowed in (("https://app.example.test", True), ("https://untrusted.example.test", False)):
            response = client.options("/api/health", headers={"Origin": origin, "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "Authorization,X-Scope-ID"})
            assert (response.headers.get("access-control-allow-origin") == origin) == allowed
        init.assert_not_called()
        scheduler.assert_not_called()
        schema.assert_called_once()
print("production startup policy passed without network")
''')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_settings_load_secret_mounts_and_reject_missing_mount(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "key"
            path.write_text(secrets.token_urlsafe(48) + "\n")
            result = self.run_child('''
from app.config import settings
assert len(settings.SECRET_KEY) >= 32
print("mounted secret accepted")
''', SECRET_KEY="", SECRET_KEY_FILE=str(path))
            self.assertEqual(result.returncode, 0, result.stderr)
            result = self.run_child('''
import sys
from app.startup_policy import ConfigurationError
try:
    from app.config import settings
except ConfigurationError as exc:
    print(str(exc))
    sys.exit(23)
''', SECRET_KEY="", SECRET_KEY_FILE=str(path) + "-missing")
            self.assertEqual(result.returncode, 23)
            self.assertNotIn(directory, result.stdout + result.stderr)

    def test_production_schema_failure_prevents_scheduler_and_initialization(self):
        result = self.run_child('''
from unittest.mock import patch
from app.main import startup
with patch("app.main.require_schema_head", side_effect=RuntimeError("schema not ready")), patch("app.main.init_and_seed") as init, patch("app.main.start_scheduler") as scheduler:
    try:
        startup()
    except RuntimeError:
        pass
    else:
        raise AssertionError("production accepted an unmigrated database")
    init.assert_not_called()
    scheduler.assert_not_called()
''', SCHEDULER_ENABLED="true")
        self.assertEqual(result.returncode, 0, result.stderr)
