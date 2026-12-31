"""Offline schema management. Explicit migration URL; never loads runtime settings."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys


def migration_config():
    from alembic.config import Config
    return Config(str(Path(__file__).resolve().parents[1] / "backend" / "alembic.ini"))


def baseline_metadata():
    """Build frozen revision metadata without executing DDL or importing models."""
    import sqlalchemy as sa
    path = Path(__file__).resolve().parents[1] / "backend/migrations/versions/0001_baseline.py"
    spec = importlib.util.spec_from_file_location("frozen_baseline", path)
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)

    class Schema:
        def __init__(self):
            self.metadata = sa.MetaData()

        @staticmethod
        def f(name):
            return name

        def create_table(self, name, *columns, **kw):
            return sa.Table(name, self.metadata, *columns, **kw)

        def create_index(self, name, table, columns, **kw):
            sa.Index(name, *(self.metadata.tables[table].c[c] for c in columns), **kw)

    schema = Schema()
    revision.populate(schema)
    return schema.metadata


def verify_baseline(connection):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    # Do not silently stamp an arbitrary database. All tables, columns, types,
    # indexes, nullability and foreign keys must match the frozen baseline.
    from sqlalchemy import inspect
    expected = baseline_metadata()
    context = MigrationContext.configure(connection, opts={"compare_type": True, "compare_server_default": True})
    if compare_metadata(context, expected):
        raise ValueError("baseline schema differs; reconcile offline before adoption")
    inspector = inspect(connection)
    for table in expected.sorted_tables:
        actual_pk = inspector.get_pk_constraint(table.name)["constrained_columns"]
        if actual_pk != [c.name for c in table.primary_key.columns]:
            raise ValueError("baseline primary key differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("upgrade", "verify-baseline", "adopt-baseline", "current"))
    parser.add_argument("--confirm-backup", action="store_true")
    args = parser.parse_args()
    engine = None
    try:
        from alembic import command
        from sqlalchemy import create_engine, inspect
        from app.secret_source import mounted_secrets
        values = mounted_secrets({"DB_URL": os.environ.get("MIGRATION_DB_URL", ""),
                                  "DB_URL_FILE": os.environ.get("MIGRATION_DB_URL_FILE", "")})
        if not values.get("DB_URL"):
            raise ValueError()
        engine = create_engine(values["DB_URL"], hide_parameters=True)
        config = migration_config()
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            if args.operation in ("verify-baseline", "adopt-baseline"):
                if inspect(connection).has_table("alembic_version"):
                    raise ValueError()
                verify_baseline(connection)
                if args.operation == "adopt-baseline":
                    if not args.confirm_backup:
                        raise ValueError()
                    command.stamp(config, "0001_baseline")
            elif args.operation == "upgrade":
                # An unversioned non-empty database must be verified and adopted.
                tables = inspect(connection).get_table_names()
                if tables and "alembic_version" not in tables:
                    raise ValueError()
                command.upgrade(config, "head")
            else:
                from app.core.schema_version import require_schema_head
                require_schema_head(engine)
        print(json.dumps({"event": "schema_" + args.operation, "result": "ok"}))
        return 0
    except Exception:
        print(json.dumps({"event": "schema_operation_failed", "result": "failed"}), file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
