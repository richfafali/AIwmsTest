"""Frozen migrations, explicit adoption and fail-closed runtime version tests."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.core.schema_version import require_schema_head, SCHEMA_HEAD

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/migrate_db.py"
spec = importlib.util.spec_from_file_location("schema_cli", SCRIPT)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class SchemaMigrationTests(unittest.TestCase):
    def test_audit_retry_preserves_history_and_rejects_schema_drift(self):
        engine = create_engine("sqlite://")
        config = cli.migration_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.execute(text("INSERT INTO audit_events(action,result,trace_id) VALUES ('synthetic','success','synthetic')"))
            connection.execute(text("UPDATE alembic_version SET version_num='0003_access_boundary'"))
            command.upgrade(config, "head")
            self.assertEqual(connection.scalar(text("SELECT COUNT(*) FROM audit_events")), 1)
            connection.execute(text("UPDATE alembic_version SET version_num='0003_access_boundary'"))
            connection.execute(text("ALTER TABLE audit_events ADD COLUMN unreviewed TEXT"))
        with self.assertRaises(RuntimeError):
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        with self.assertRaises(RuntimeError):
            require_schema_head(engine)
        engine.dispose()

    def test_partial_upgrade_reuses_verified_journal_and_preserves_column_expansion(self):
        # Model a process interruption after DDL, before the revision stamp.
        engine = create_engine("sqlite://")
        config = cli.migration_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.execute(text("UPDATE alembic_version SET version_num='0001_baseline'"))
            command.upgrade(config, "head")
        require_schema_head(engine)
        with engine.begin() as connection:
            connection.execute(text("UPDATE alembic_version SET version_num='0001_baseline'"))
            connection.execute(text("ALTER TABLE password_rewrap_journal ADD COLUMN unexpected TEXT"))
        with self.assertRaises(RuntimeError):
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        with self.assertRaises(RuntimeError):
            require_schema_head(engine)
        engine.dispose()

    def test_cli_empty_upgrade_and_existing_database_adoption_require_explicit_backup(self):
        import contextlib
        import io
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(prefix="aiwms_cli_test_") as directory:
            url = "sqlite:///" + str(Path(directory) / "isolated_test.db")
            env = {"MIGRATION_DB_URL":url, "MIGRATION_DB_URL_FILE":""}
            def invoke(operation, *args):
                with patch.dict(os.environ, env), patch("sys.argv", [str(SCRIPT), operation, *args]), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    return cli.main()
            engine = create_engine(url)
            cli.baseline_metadata().create_all(engine)
            self.assertEqual(invoke("upgrade"), 1)
            self.assertEqual(invoke("verify-baseline"), 0)
            self.assertEqual(invoke("adopt-baseline"), 1)
            self.assertNotIn("alembic_version", inspect(engine).get_table_names())
            self.assertEqual(invoke("adopt-baseline", "--confirm-backup"), 0)
            self.assertEqual(invoke("upgrade"), 0)
            self.assertEqual(invoke("current"), 0)
            require_schema_head(engine)
            engine.dispose()

    def test_new_upgrade_version_gate_retry_and_non_destructive_rollback(self):
        with tempfile.TemporaryDirectory(prefix="aiwms_schema_test_") as directory:
            engine = create_engine("sqlite:///" + str(Path(directory) / "isolated_test.db"))
            config = cli.migration_config()
            with self.assertRaises(RuntimeError):
                require_schema_head(engine)
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "0001_baseline")
                cli.verify_baseline(connection)
                connection.execute(text("INSERT INTO users(id,username,password_hash,role) VALUES(1,'synthetic-existing','synthetic-hash','tester')"))
                connection.execute(text("INSERT INTO env_db_configs(id,env_config_id,name,db_type,db_password) VALUES(1,1,'synthetic','mysql','synthetic-before')"))
            with self.assertRaises(RuntimeError):
                require_schema_head(engine)
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                command.upgrade(config, "head")
                self.assertEqual(connection.execute(text("SELECT db_password FROM env_db_configs")).scalar_one(), "synthetic-before")
                self.assertEqual(connection.execute(text("SELECT role,is_active,auth_version FROM users WHERE id=1")).one(), ("tester", 1, 0))
                self.assertEqual(connection.scalar(text("SELECT COUNT(*) FROM resource_grants")), 0)
                self.assertEqual(connection.scalar(text("SELECT COUNT(*) FROM scopes")), 0)
                self.assertEqual(connection.scalar(text("SELECT COUNT(*) FROM scope_memberships")), 0)
                self.assertIsNone(connection.scalar(text("SELECT scope_id FROM env_db_configs WHERE id=1")))
            require_schema_head(engine)
            self.assertEqual(len(inspect(engine).get_table_names()), 32)
            with self.assertRaises(RuntimeError):
                with engine.begin() as connection:
                    config.attributes["connection"] = connection
                    command.downgrade(config, "0001_baseline")
            require_schema_head(engine)
            with engine.begin() as connection:
                connection.execute(text("UPDATE alembic_version SET version_num='unknown'"))
            with self.assertRaises(RuntimeError):
                require_schema_head(engine)
            engine.dispose()

    def test_adoption_matches_frozen_schema_and_rejects_drift(self):
        engine = create_engine("sqlite://")
        cli.baseline_metadata().create_all(engine)
        with engine.begin() as connection:
            cli.verify_baseline(connection)
            config = cli.migration_config()
            config.attributes["connection"] = connection
            command.stamp(config, "0001_baseline")
            command.upgrade(config, "head")
        require_schema_head(engine)
        engine.dispose()
        engine = create_engine("sqlite://")
        cli.baseline_metadata().create_all(engine)
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN unreviewed TEXT"))
            with self.assertRaises(ValueError):
                cli.verify_baseline(connection)
        engine.dispose()

    def test_cli_never_falls_back_to_runtime_url_or_exposes_driver_error(self):
        import contextlib
        import io
        import os
        from unittest.mock import patch
        with patch.dict(os.environ, {"DB_URL":"sqlite://", "MIGRATION_DB_URL":"", "MIGRATION_DB_URL_FILE":""}), patch("sys.argv", [str(SCRIPT),"upgrade"]):
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                self.assertEqual(cli.main(), 1)
            self.assertEqual(output.getvalue().strip(), '{"event": "schema_operation_failed", "result": "failed"}')

    def test_sqlite_synthetic_backup_restores_schema_links_and_encrypted_password(self):
        import sqlite3
        from cryptography.fernet import Fernet
        from app.core.crypto import SecretCipher
        from app.services.password_migration import migrate_batch
        with tempfile.TemporaryDirectory(prefix="aiwms_restore_test_") as directory:
            source = Path(directory) / "source_test.db"
            restored = Path(directory) / "restored_test.db"
            engine = create_engine("sqlite:///" + str(source))
            cipher = SecretCipher({"synthetic":Fernet.generate_key().decode()}, "synthetic")
            with engine.begin() as connection:
                config = cli.migration_config()
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
                connection.execute(text("INSERT INTO env_configs(id,name,category,env_type,db_type,db_host,db_port,db_name,db_user,db_password,status) VALUES(123,'synthetic','WMS','STG','mysql','stub.invalid',3306,'synthetic','synthetic','synthetic-before','enabled')"))
                connection.execute(text("INSERT INTO env_db_configs(id,env_config_id,name,db_type,db_password) VALUES(1,123,'synthetic','mysql','synthetic-before')"))
                migrate_batch(connection, cipher, "synthetic", table_name="env_configs", allow_plaintext=True, dry_run=False)
                migrate_batch(connection, cipher, "synthetic", table_name="env_db_configs", allow_plaintext=True, dry_run=False)
            engine.dispose()
            with sqlite3.connect(source) as original, sqlite3.connect(restored) as recovered:
                original.backup(recovered)
            recovered_engine = create_engine("sqlite:///" + str(restored))
            require_schema_head(recovered_engine)
            with recovered_engine.connect() as connection:
                row = connection.execute(text("SELECT env_config_id, db_password FROM env_db_configs")).one()
                self.assertEqual(row.env_config_id, 123)
                self.assertEqual(cipher.decrypt(row.db_password), "synthetic-before")
                self.assertEqual(connection.execute(text("SELECT COUNT(*) FROM env_db_configs d JOIN env_configs e ON e.id=d.env_config_id")).scalar_one(), 1)
                self.assertEqual(connection.execute(text("SELECT COUNT(*) FROM password_rewrap_journal")).scalar_one(), 2)
                self.assertEqual(connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one(), SCHEMA_HEAD)
            recovered_engine.dispose()
