"""Add account status and empty explicit grants; never remap existing roles."""
from alembic import op
import sqlalchemy as sa

revision = "0003_access_boundary"
down_revision = "0002_password_storage"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if "is_active" not in {c["name"] for c in sa.inspect(connection).get_columns("users")}:
        op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    if "auth_version" not in {c["name"] for c in sa.inspect(connection).get_columns("users")}:
        op.add_column("users", sa.Column("auth_version", sa.Integer(), nullable=False, server_default=sa.text("0")))
    if not sa.inspect(connection).has_table("resource_grants"):
        op.create_table("resource_grants",
                        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
                        sa.Column("user_id", sa.Integer(), nullable=False, index=True),
                        sa.Column("method", sa.String(8), nullable=False),
                        sa.Column("path", sa.String(512), nullable=False),
                        sa.UniqueConstraint("user_id", "method", "path"))


def downgrade():
    raise RuntimeError("retain account state and grants; use reviewed compatible release or backup restore")
