"""Expand before writing authenticated ciphertext; provision encrypted undo data."""
from alembic import op
import sqlalchemy as sa

revision = "0002_password_storage"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    # MySQL DDL can commit independently. Check each column so a failed upgrade
    # can be retried; do not shrink or alter values on rollback.
    for table, nullable in (("env_configs", False), ("env_db_configs", True)):
        column = next(c for c in sa.inspect(connection).get_columns(table) if c["name"] == "db_password")
        if not isinstance(column["type"], sa.Text):
            with op.batch_alter_table(table) as batch:
                batch.alter_column("db_password", existing_type=column["type"],
                                   type_=sa.Text(), existing_nullable=nullable)
    expected = sa.MetaData()
    sa.Table("password_rewrap_journal", expected,
             sa.Column("run_id", sa.String(64), primary_key=True),
             sa.Column("resource_table", sa.String(32), primary_key=True),
             sa.Column("row_id", sa.BigInteger(), primary_key=True),
             sa.Column("before_encrypted", sa.Text(), nullable=False),
             sa.Column("after_value", sa.Text(), nullable=False))
    sa.Table("secret_rewrap_journal", expected,
             sa.Column("run_id", sa.String(64), primary_key=True),
             sa.Column("row_id", sa.BigInteger(), primary_key=True),
             sa.Column("before_encrypted", sa.Text(), nullable=False),
             sa.Column("after_value", sa.Text(), nullable=False))
    for table in expected.sorted_tables:
        if sa.inspect(connection).has_table(table.name):
            from alembic.autogenerate import compare_metadata
            from alembic.migration import MigrationContext
            ctx = MigrationContext.configure(connection, opts={
                "include_object": lambda obj, name, kind, reflected, compare_to:
                    kind != "table" or name == table.name})
            only = sa.MetaData()
            table.to_metadata(only)
            if compare_metadata(ctx, only):
                raise RuntimeError("journal schema mismatch")
            primary = sa.inspect(connection).get_pk_constraint(table.name)["constrained_columns"]
            if primary != [column.name for column in table.primary_key.columns]:
                raise RuntimeError("journal primary key mismatch")
        else:
            table.create(connection)


def downgrade():
    # Deliberately retain expanded columns and encrypted undo journals. Older
    # releases cannot read v2: restore an approved backup or use the bridge.
    raise RuntimeError("use bridge rollback or approved backup restore; no destructive downgrade")
