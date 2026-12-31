"""Add empty scope identities and nullable, unmapped resource boundaries."""
from alembic import op
import sqlalchemy as sa

revision = "0005_resource_scopes"
down_revision = "0004_trusted_audit"
branch_labels = None
depends_on = None

TABLES = ("test_cases", "test_steps", "scenarios", "scenario_steps", "test_plans",
          "test_plan_cases", "test_executions", "defects", "env_configs",
          "env_variables", "env_db_configs")


def upgrade():
    connection = op.get_bind()
    if not sa.inspect(connection).has_table("scopes"):
        op.create_table("scopes", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                        sa.Column("name", sa.String(64), nullable=False),
                        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    if not sa.inspect(connection).has_table("scope_memberships"):
        op.create_table("scope_memberships", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
                        sa.Column("user_id", sa.BigInteger(), nullable=False),
                        sa.Column("scope_id", sa.Integer(), nullable=False),
                        sa.Column("permission", sa.String(8), nullable=False, server_default=sa.text("'read'")),
                        sa.UniqueConstraint("user_id", "scope_id"))
        op.create_index("ix_scope_memberships_user_id", "scope_memberships", ["user_id"])
        op.create_index("ix_scope_memberships_scope_id", "scope_memberships", ["scope_id"])
    # users.id is BIGINT. SQLite INTEGER already represents signed 64-bit IDs.
    if connection.dialect.name == "mysql":
        column = next(c for c in sa.inspect(connection).get_columns("resource_grants") if c["name"] == "user_id")
        if not isinstance(column["type"], sa.BigInteger):
            op.alter_column("resource_grants", "user_id", existing_type=column["type"],
                            type_=sa.BigInteger(), existing_nullable=False)
    for table in TABLES:
        columns = {c["name"]: c for c in sa.inspect(connection).get_columns(table)}
        if "scope_id" not in columns:
            op.add_column(table, sa.Column("scope_id", sa.Integer(), nullable=True))
        column = next(c for c in sa.inspect(connection).get_columns(table) if c["name"] == "scope_id")
        if not isinstance(column["type"], sa.Integer) or not column["nullable"] or column.get("default") is not None:
            raise RuntimeError("scope schema mismatch")
        if not any(i["column_names"] == ["scope_id"] and not i["unique"] for i in sa.inspect(connection).get_indexes(table)):
            op.create_index("ix_" + table + "_scope_id", table, ["scope_id"])
    # Retrying an interrupted DDL must not silently accept a different grant model.
    for table, expected in (("scopes", {"id", "name", "is_active"}),
                            ("scope_memberships", {"id", "user_id", "scope_id", "permission"})):
        inspector = sa.inspect(connection)
        columns = {c["name"]: c for c in inspector.get_columns(table)}
        if set(columns) != expected or inspector.get_pk_constraint(table)["constrained_columns"] != ["id"]:
            raise RuntimeError("scope schema mismatch")
        if any(c["nullable"] for c in columns.values()):
            raise RuntimeError("scope schema mismatch")
        for name in expected & {"id", "user_id", "scope_id"}:
            if not isinstance(columns[name]["type"], sa.Integer):
                raise RuntimeError("scope schema mismatch")
        text_column, length = ("name", 64) if table == "scopes" else ("permission", 8)
        if not isinstance(columns[text_column]["type"], sa.String) or columns[text_column]["type"].length != length:
            raise RuntimeError("scope schema mismatch")
    inspector = sa.inspect(connection)
    if not any(set(c["column_names"]) == {"user_id", "scope_id"} for c in inspector.get_unique_constraints("scope_memberships")):
        raise RuntimeError("scope schema mismatch")


def downgrade():
    raise RuntimeError("retain resource mappings; use a compatible release or approved backup restore")
