"""Synthetic password batches only; SQLite does not prove MySQL DDL/locking."""
import unittest

from cryptography.fernet import Fernet
from sqlalchemy import create_engine, insert, select, update

from app.core.crypto import SecretCipher, SecretStorageError
from app.services.password_migration import metadata, tables, journal, migrate_batch, rollback_batch
from app.services.secret_migration import MigrationConflict


class PasswordMigrationTests(unittest.TestCase):
    def test_password_cli_targets_dry_run_apply_undo_and_separate_identity(self):
        import tempfile
        from pathlib import Path
        import test_application_policy as policy
        script = Path(__file__).resolve().parents[2] / "scripts/rewrap_secrets.py"
        with tempfile.TemporaryDirectory(prefix="aiwms_password_cli_test_") as directory:
            result = policy.ApplicationPolicyTests().run_child('''
import contextlib, io, json, os, runpy, socket, sys
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(AssertionError("network forbidden"))
from app.config import settings
from app.services.password_migration import metadata, tables
from sqlalchemy import create_engine, insert, select
engine = create_engine(settings.DB_URL)
metadata.create_all(engine)
with engine.begin() as connection:
    for table in tables.values():
        connection.execute(insert(table).values(id=1,db_password="synthetic-cli-private-marker"))  # pragma: allowlist secret -- isolated CLI fixture only
main = runpy.run_path(SCRIPT_PATH)["main"]
def invoke(target,*flags,expected=0):
    sys.argv = ["rewrap_secrets.py","synthetic-cli","--target",target,*flags]
    stdout,stderr = io.StringIO(),io.StringIO()
    with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
        assert main() == expected
    assert "synthetic-cli-private-marker" not in stdout.getvalue()+stderr.getvalue()
    return json.loads(stdout.getvalue()) if stdout.getvalue() else None
os.environ["MIGRATION_DB_URL"] = ""
os.environ["MIGRATION_DB_URL_FILE"] = ""
invoke("env_configs","--allow-plaintext",expected=1)  # never use runtime credentials as fallback
os.environ["MIGRATION_DB_URL"] = settings.DB_URL
for name,table in tables.items():
    invoke(name,"--create-journal","--apply",expected=1)
    assert invoke(name,"--allow-plaintext")["dry_run"] is True
    assert invoke(name,"--allow-plaintext","--apply")["changed"] == 1
    assert invoke(name,"--apply")["changed"] == 0
    assert invoke(name,"--rollback","--apply")["changed"] == 1
    with engine.connect() as connection:
        assert connection.execute(select(table.c.db_password)).scalar_one() == "synthetic-cli-private-marker"
engine.dispose()
'''.replace("SCRIPT_PATH",repr(str(script))),APP_ENV="test",
                DB_URL="sqlite:///" + str(Path(directory) / "isolated_test.db"))
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)

    def setUp(self):
        self.engine = create_engine("sqlite://")
        metadata.create_all(self.engine)
        self.keys = {k: Fernet.generate_key().decode() for k in ("old", "new")}
        self.old = SecretCipher(self.keys, "old")
        self.new = SecretCipher(self.keys, "new")
        self.before = ["synthetic-plaintext", "", self.old.encrypt("合成"), None]
        with self.engine.begin() as connection:
            for table in tables.values():
                connection.execute(insert(table), [dict(id=i+1, db_password=v) for i, v in enumerate(self.before)])

    def tearDown(self):
        self.engine.dispose()

    def values(self, name):
        with self.engine.connect() as connection:
            table = tables[name]
            return connection.execute(select(table.c.db_password).order_by(table.c.id)).scalars().all()

    def test_both_tables_dry_run_resume_rotate_undo_and_idempotency(self):
        for name in tables:
            with self.subTest(target=name):
                options = dict(table_name=name, allow_plaintext=True)
                with self.engine.begin() as connection:
                    with self.assertRaises(SecretStorageError):
                        migrate_batch(connection, self.new, "synthetic", table_name=name)
                    self.assertEqual(migrate_batch(connection, self.new, "synthetic", **options)["changed"], 3)
                self.assertEqual(self.values(name), self.before)
                with self.engine.begin() as connection:
                    result = migrate_batch(connection, self.new, "synthetic", batch_size=2, dry_run=False, **options)
                self.assertEqual(result["next_id"], 2)
                with self.engine.begin() as connection:
                    migrate_batch(connection, self.new, "synthetic", after_id=2, dry_run=False, **options)
                    self.assertEqual(migrate_batch(connection, self.new, "synthetic", dry_run=False, **options)["changed"], 0)
                    self.assertEqual(rollback_batch(connection, self.old, "synthetic", table_name=name)["changed"], 3)
                values = self.values(name)
                self.assertEqual([self.old.decrypt(v) if v is not None else None for v in values],
                                 ["synthetic-plaintext", "", "合成", None])
                with self.engine.begin() as connection:
                    rollback_batch(connection, self.old, "synthetic", table_name=name, dry_run=False)
                    self.assertEqual(rollback_batch(connection, self.old, "synthetic", table_name=name, dry_run=False)["changed"], 0)
                self.assertEqual(self.values(name), self.before)

    def test_failure_rolls_back_batch_and_undo_rejects_later_edit(self):
        table = tables["env_configs"]
        with self.engine.begin() as connection:
            connection.execute(update(table).where(table.c.id == 3).values(db_password="enc:v2:new:damaged"))  # pragma: allowlist secret -- deliberately invalid synthetic ciphertext
        before = self.values("env_configs")
        with self.assertRaises(SecretStorageError):
            with self.engine.begin() as connection:
                migrate_batch(connection, self.new, "synthetic", table_name="env_configs", allow_plaintext=True, dry_run=False)
        self.assertEqual(self.values("env_configs"), before)
        with self.engine.begin() as connection:
            self.assertEqual(connection.execute(select(journal)).all(), [])
            connection.execute(update(table).where(table.c.id == 3).values(db_password=self.before[2]))
            migrate_batch(connection, self.new, "synthetic", table_name="env_configs", allow_plaintext=True, dry_run=False)
            connection.execute(update(table).where(table.c.id == 2).values(db_password=self.new.encrypt("later edit")))
        edited = self.values("env_configs")
        with self.assertRaises(MigrationConflict):
            with self.engine.begin() as connection:
                rollback_batch(connection, self.old, "synthetic", table_name="env_configs", dry_run=False)
        self.assertEqual(self.values("env_configs"), edited)

    def test_password_orm_and_api_serialization_in_isolated_process(self):
        import test_application_policy as policy
        result = policy.ApplicationPolicyTests().run_child('''
import socket
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(AssertionError("network forbidden"))
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.database import Base
from app import models
from app.crud import env_config as env, env_db_config as child
from app.schemas.env_config import EnvConfigCreate, EnvConfigUpdate, EnvConfigOut
from app.schemas.env_db_config import EnvDbConfigCreate, EnvDbConfigUpdate, EnvDbConfigOut
from app.core.crypto import SecretStorageError
engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
marker = "synthetic-private-password-合成"
with Session(engine) as db:
    parent = env.create_env_config(db, EnvConfigCreate(name="synthetic", category="WMS",env_type="STG",
        db_host="stub.invalid", db_name="synthetic", db_user="synthetic", db_password=marker))
    nested = child.create_db_config(db, parent.id, EnvDbConfigCreate(name="synthetic", db_password=marker))
    for obj, table, dto, update_fn, update_dto, options in (
        (parent,"env_configs",EnvConfigOut,env.update_env_config,EnvConfigUpdate,{}),
        (nested,"env_db_configs",EnvDbConfigOut,child.update_db_config,EnvDbConfigUpdate,{})):
        raw = db.execute(text("SELECT db_password FROM " + table + " WHERE id=:id"), {"id":obj.id}).scalar_one()
        assert raw.startswith("enc:v2:") and marker not in raw
        assert obj.db_password == marker  # internal driver callers retain plaintext contract
        assert dto.model_validate(obj).model_dump()["db_password"] == "******"
        assert marker not in dto.model_validate(obj).model_dump_json()
        update_fn(db, obj.id, update_dto(db_password="******", remark="synthetic edit"))
        assert db.execute(text("SELECT db_password FROM " + table + " WHERE id=:id"), {"id":obj.id}).scalar_one() == raw
        db.execute(text("UPDATE " + table + " SET db_password=:value WHERE id=:id"), {"value":marker,"id":obj.id})
        db.commit(); db.refresh(obj)
        assert obj.db_password == marker  # explicit legacy plaintext bridge
        update_fn(db,obj.id,update_dto(db_password=""))
        assert obj.db_password == ""
    try:
        child.create_db_config(db,parent.id,EnvDbConfigCreate(name="reject",db_password="******"))
    except HTTPException as exc:
        assert exc.status_code == 422
    else:
        raise AssertionError("new placeholder accepted")
    db.execute(text("UPDATE env_configs SET db_password='enc:v2:missing:damaged'")); db.commit()  # pragma: allowlist secret -- deliberately invalid synthetic ciphertext
    try:
        db.refresh(parent)
    except SecretStorageError as exc:
        assert marker not in str(exc)
    else:
        raise AssertionError("damaged value read as plaintext")
engine.dispose()
''', APP_ENV="test", DB_URL="sqlite://")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
