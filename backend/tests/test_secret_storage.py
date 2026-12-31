"""Synthetic-only authenticated storage, interrupted rewrap and safe rollback."""
import base64
import hashlib
import secrets
import unittest

from cryptography.fernet import Fernet
from sqlalchemy import create_engine, insert, select, update

from app.core.crypto import SecretCipher, SecretStorageError
from app.services.secret_migration import (
    MigrationConflict, journal, metadata, migrate_batch, rollback_batch, variables,
)


def legacy_fixture(value, key):
    # Reproduce the existing storage writer solely to create synthetic fixtures.
    digest = hashlib.sha256(key.encode()).digest()
    raw = value.encode("utf-8")
    return "enc:" + base64.b64encode(bytes(b ^ digest[i % len(digest)] for i, b in enumerate(raw))).decode()


class SecretStorageTests(unittest.TestCase):
    def setUp(self):
        self.keys = {name: Fernet.generate_key().decode() for name in ("old", "new")}
        self.legacy_key = secrets.token_urlsafe(48)
        self.old = SecretCipher(self.keys, "old", self.legacy_key)
        self.new = SecretCipher(self.keys, "new", self.legacy_key)

    def test_authenticated_roundtrip_empty_unicode_randomization_and_rotation(self):
        for value in ("", "合成配置🔐", secrets.token_urlsafe(48)):
            encrypted = self.old.encrypt(value)
            self.assertNotEqual(encrypted, self.old.encrypt(value))
            self.assertEqual(self.new.decrypt(encrypted), value)
            rotated = self.new.encrypt(self.new.decrypt(encrypted))
            self.assertTrue(rotated.startswith("enc:v2:new:"))
            self.assertEqual(self.old.decrypt(rotated), value)  # bridge rollback retains both keys

    def test_tampered_missing_wrong_keys_and_version_never_fall_back(self):
        value = self.new.encrypt("synthetic-private-marker")
        cases = (value.replace(":new:", ":missing:"), value[:-10] + "tampered",
                 "enc:v99:unsupported", "enc:!!!", "synthetic-private-marker")
        for candidate in cases:
            with self.subTest(candidate_type=candidate[:8]):
                with self.assertRaises(SecretStorageError) as caught:
                    self.new.decrypt(candidate)
                self.assertNotIn("synthetic-private-marker", str(caught.exception))
        wrong = SecretCipher({"new": Fernet.generate_key().decode()}, "new")
        with self.assertRaises(SecretStorageError):
            wrong.decrypt(value)
        same_material = SecretCipher({"new": self.keys["new"], "alias": self.keys["new"]}, "alias")
        with self.assertRaises(SecretStorageError):
            same_material.decrypt(value.replace(":new:", ":alias:"))

    def test_legacy_explicit_key_and_plaintext_require_opt_in(self):
        legacy = legacy_fixture("合成旧值", self.legacy_key)
        self.assertEqual(self.new.decrypt(legacy), "合成旧值")
        with self.assertRaises(SecretStorageError):
            SecretCipher(self.keys, "new").decrypt(legacy)
        self.assertEqual(self.new.decrypt("synthetic", allow_plaintext=True), "synthetic")
        for keyring, kid in (({}, "new"), (self.keys, "missing"), ({"bad:kid":self.keys["new"]}, "bad:kid"),
                             ({"new":"synthetic-invalid-key"}, "new"), ("invalid-json", "new")):
            with self.subTest(kid=kid), self.assertRaises(SecretStorageError):
                SecretCipher(keyring, kid)


class SecretMigrationTests(unittest.TestCase):
    def setUp(self):
        SecretStorageTests.setUp(self)
        self.engine = create_engine("sqlite://")
        metadata.create_all(self.engine)  # Isolated in-memory fixture; never application startup.
        self.originals = [
            {"id":1, "var_key":"normal", "var_value":"public-synthetic", "var_type":"string", "is_encrypted":0},
            {"id":2, "var_key":"secret", "var_value":legacy_fixture("旧秘密", self.legacy_key), "var_type":"secret", "is_encrypted":1},
            {"id":3, "var_key":"api_token", "var_value":"synthetic-plaintext", "var_type":"string", "is_encrypted":0},
            {"id":4, "var_key":"password", "var_value":self.old.encrypt(""), "var_type":"secret", "is_encrypted":1},
        ]
        with self.engine.begin() as connection:
            connection.execute(insert(variables), self.originals)

    def tearDown(self):
        self.engine.dispose()

    def rows(self):
        with self.engine.connect() as connection:
            return [dict(row) for row in connection.execute(select(variables).order_by(variables.c.id)).mappings()]

    def test_dry_run_no_mutation_and_plaintext_requires_explicit_review(self):
        with self.engine.begin() as connection:
            with self.assertRaises(SecretStorageError):
                migrate_batch(connection, self.new, "synthetic")
            result = migrate_batch(connection, self.new, "synthetic", allow_plaintext=True)
            self.assertEqual(result["changed"], 3)
            self.assertEqual(connection.execute(select(journal)).all(), [])
        self.assertEqual(self.rows(), self.originals)

    def test_batch_interrupt_resume_rotation_and_rollback_exact_bytes(self):
        with self.engine.begin() as connection:
            first = migrate_batch(connection, self.new, "synthetic", batch_size=2, dry_run=False)
        self.assertEqual(first["next_id"], 2)
        # Interrupted between committed batches; resume from the committed cursor.
        with self.engine.begin() as connection:
            migrate_batch(connection, self.new, "synthetic", after_id=2,
                          allow_plaintext=True, dry_run=False)
        with self.engine.begin() as connection:
            retry = migrate_batch(connection, self.new, "synthetic", dry_run=False)
            self.assertEqual(retry["changed"], 0)
            for row in connection.execute(select(journal)):
                self.assertTrue(row.before_encrypted.startswith("enc:v2:new:"))
                self.assertNotIn("synthetic-plaintext", row.before_encrypted)
        rows = self.rows()
        self.assertEqual(rows[0], self.originals[0])
        for row, value in zip(rows[1:], ("旧秘密", "synthetic-plaintext", "")):
            self.assertEqual(self.old.decrypt(row["var_value"]), value)
        with self.engine.begin() as connection:
            self.assertEqual(rollback_batch(connection, self.old, "synthetic")["changed"], 3)
        self.assertEqual(self.rows(), rows)  # rollback dry-run
        with self.engine.begin() as connection:
            rollback_batch(connection, self.old, "synthetic", dry_run=False)
        self.assertEqual(self.rows(), self.originals)
        with self.engine.begin() as connection:
            self.assertEqual(rollback_batch(connection, self.old, "synthetic", dry_run=False)["changed"], 0)

    def test_failure_rolls_back_whole_batch_and_retry(self):
        with self.engine.begin() as connection:
            connection.execute(update(variables).where(variables.c.id == 4).values(var_value="enc:v2:new:damaged"))
        before = self.rows()
        with self.assertRaises(SecretStorageError):
            with self.engine.begin() as connection:
                migrate_batch(connection, self.new, "synthetic", allow_plaintext=True, dry_run=False)
        self.assertEqual(self.rows(), before)
        with self.engine.begin() as connection:
            self.assertEqual(connection.execute(select(journal)).all(), [])
            connection.execute(update(variables).where(variables.c.id == 4).values(var_value=self.originals[3]["var_value"]))
        with self.engine.begin() as connection:
            self.assertEqual(migrate_batch(connection, self.new, "synthetic", allow_plaintext=True,
                                          dry_run=False)["changed"], 3)

    def test_rollback_refuses_to_overwrite_post_migration_edit(self):
        with self.engine.begin() as connection:
            migrate_batch(connection, self.new, "synthetic", allow_plaintext=True, dry_run=False)
            connection.execute(update(variables).where(variables.c.id == 3).values(var_value=self.new.encrypt("edited")))
        before = self.rows()
        with self.assertRaises(MigrationConflict):
            with self.engine.begin() as connection:
                rollback_batch(connection, self.new, "synthetic", dry_run=False)
        self.assertEqual(self.rows(), before)


class SensitiveWriteTests(unittest.TestCase):
    def test_offline_cli_defaults_to_dry_run_and_roundtrips(self):
        from pathlib import Path
        import tempfile
        import test_application_policy as policy
        script_path = Path(__file__).resolve().parents[2] / "scripts" / "rewrap_secrets.py"
        with tempfile.TemporaryDirectory(prefix="aiwms_secret_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child('''
import contextlib
import io
import json
import runpy
import socket
import sys
socket.socket.connect = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network forbidden"))
from app.config import settings
import os
os.environ["MIGRATION_DB_URL"] = settings.DB_URL  # Synthetic isolated fixture only.
from app.services.secret_migration import variables, journal
from sqlalchemy import create_engine, insert, select
engine = create_engine(settings.DB_URL)
variables.create(engine)
with engine.begin() as connection:
    connection.execute(insert(variables).values(id=1,var_key="api_token",var_value="synthetic-cli-plaintext",
                                                var_type="string",is_encrypted=0))
main = runpy.run_path(SCRIPT_PATH)["main"]
def invoke(*args):
    sys.argv = ["rewrap_secrets.py", "synthetic-cli", *args]
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        assert main() == 0
    assert "synthetic-cli-plaintext" not in stdout.getvalue()
    return json.loads(stdout.getvalue())
assert invoke("--allow-plaintext")["dry_run"] is True
with engine.connect() as connection:
    assert connection.execute(select(variables.c.var_value)).scalar_one() == "synthetic-cli-plaintext"
invoke("--create-journal", "--apply")
assert invoke("--allow-plaintext", "--apply")["changed"] == 1
with engine.connect() as connection:
    assert connection.execute(select(variables.c.var_value)).scalar_one().startswith("enc:v2:")
assert invoke("--rollback", "--apply")["changed"] == 1
with engine.connect() as connection:
    assert connection.execute(select(variables.c.var_value)).scalar_one() == "synthetic-cli-plaintext"
engine.dispose()
'''.replace("SCRIPT_PATH", repr(str(script_path))), APP_ENV="test",
                DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    def test_crud_in_isolated_process(self):
        import test_application_policy as policy
        result = policy.ApplicationPolicyTests().run_child('''
import socket
socket.socket.connect = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network forbidden"))
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.database import Base
from app.models.env_variable import EnvVariable
from app.crud import env_variable as crud
from app.schemas.env_variable import EnvVariableCreate, EnvVariableUpdate
from fastapi import HTTPException
engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
with Session(engine) as db:
    item = crud.create_variable(db, EnvVariableCreate(var_key="api_token", var_value="synthetic-value"))
    row = db.get(EnvVariable, item["id"])
    assert item["var_value"] == "******" and row.var_value.startswith("enc:v2:")
    assert row.var_type == "secret"
    crud.upsert_variable(db, None, "api_token", "synthetic-new", var_type="string")
    assert row.is_encrypted == 1 and row.var_type == "secret" and row.var_value.startswith("enc:v2:")
    assert crud.get_decrypted_value(db, None, "api_token") == "synthetic-new"
    before = row.var_value
    crud.update_variable(db, row.id, EnvVariableUpdate(var_value="******"))
    assert row.var_value == before
    try:
        crud.update_variable(db, row.id, EnvVariableUpdate(var_type="string"))
    except HTTPException as exc:
        assert exc.status_code == 409
    else:
        raise AssertionError("downgrade accepted")
    row.var_value = "synthetic-legacy-plaintext"
    row.var_type = "string"
    row.is_encrypted = 0
    db.commit()
    assert crud.get_variables(db)["items"][0]["var_value"] == "******"
    crud.update_variable(db, row.id, EnvVariableUpdate(description="synthetic"))
    assert row.is_encrypted == 1 and row.var_value.startswith("enc:v2:")
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite://")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
