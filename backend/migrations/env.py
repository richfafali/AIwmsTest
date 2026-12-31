"""Use only an explicitly supplied migration connection, never runtime settings."""
from alembic import context

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("use scripts/migrate_db.py with a separate migration identity")
context.configure(connection=connection, compare_type=True)
with context.begin_transaction():
    context.run_migrations()
