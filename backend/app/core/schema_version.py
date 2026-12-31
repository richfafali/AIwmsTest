"""Runtime migration gate. No DDL and no migration credentials."""
from sqlalchemy import inspect, text

SCHEMA_HEAD = "0005_resource_scopes"


def require_schema_head(engine):
    try:
        with engine.connect() as connection:
            if not inspect(connection).has_table("alembic_version"):
                raise ValueError()
            versions = connection.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
            if versions != [SCHEMA_HEAD]:
                raise ValueError()
    except Exception:
        # Drivers may include URLs and parameters in exception messages.
        raise RuntimeError("database schema unavailable or requires migration") from None
