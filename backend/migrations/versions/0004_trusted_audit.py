"""Add an empty trusted audit store without touching users or grants."""
from alembic import op
import sqlalchemy as sa

revision = "0004_trusted_audit"
down_revision = "0003_access_boundary"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if not sa.inspect(connection).has_table("audit_events"):
        op.create_table(
            "audit_events",
            sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
            sa.Column("actor_id", sa.BigInteger(), nullable=True),
            sa.Column("scope_id", sa.Integer(), nullable=True),
            sa.Column("action", sa.String(160), nullable=False),
            sa.Column("resource_id", sa.BigInteger(), nullable=True),
            sa.Column("result", sa.String(16), nullable=False),
            sa.Column("trace_id", sa.String(32), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
        for name in ("actor_id", "scope_id", "trace_id", "created_at"):
            op.create_index("ix_audit_events_" + name, "audit_events", [name])
    # MySQL DDL can commit before Alembic updates its revision. Permit a retry
    # only when the existing store has the exact expected structure.
    inspector = sa.inspect(connection)
    expected = {"id", "actor_id", "scope_id", "action", "resource_id", "result", "trace_id", "created_at"}
    columns = inspector.get_columns("audit_events")
    if {c["name"] for c in columns} != expected:
        raise RuntimeError("audit schema mismatch")
    types = {c["name"]: c for c in columns}
    for name, length in (("action", 160), ("result", 16), ("trace_id", 32)):
        if not isinstance(types[name]["type"], sa.String) or types[name]["type"].length != length or types[name]["nullable"]:
            raise RuntimeError("audit schema mismatch")
    for name in ("id", "actor_id", "scope_id", "resource_id"):
        if not isinstance(types[name]["type"], sa.Integer):
            raise RuntimeError("audit schema mismatch")
    if inspector.get_pk_constraint("audit_events")["constrained_columns"] != ["id"]:
        raise RuntimeError("audit schema mismatch")
    if not isinstance(types["created_at"]["type"], sa.DateTime) or types["created_at"]["nullable"]:
        raise RuntimeError("audit schema mismatch")
    for name in ("actor_id", "scope_id", "trace_id", "created_at"):
        if not any(i["column_names"] == [name] and not i["unique"] for i in inspector.get_indexes("audit_events")):
            raise RuntimeError("audit schema mismatch")


def downgrade():
    raise RuntimeError("retain audit history; use a compatible release or approved backup restore")
