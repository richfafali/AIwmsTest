"""Offline password rewrap. Raw columns deliberately bypass ORM decryption.

Call in a transaction with a separate migration identity. No automatic DDL.
"""
import json

from sqlalchemy import BigInteger, Column, MetaData, String, Table, Text, and_, insert, inspect, select, update

from ..core.crypto import SecretStorageError
from .secret_migration import MigrationConflict, validate_run

metadata = MetaData()
tables = {name: Table(name, metadata, Column("id", BigInteger, primary_key=True),
                      Column("db_password", Text))
          for name in ("env_configs", "env_db_configs")}
journal = Table("password_rewrap_journal", metadata,
                Column("run_id", String(64), primary_key=True),
                Column("resource_table", String(32), primary_key=True),
                Column("row_id", BigInteger, primary_key=True),
                Column("before_encrypted", Text, nullable=False),
                Column("after_value", Text, nullable=False))


def target(connection, table_name):
    if table_name not in tables:
        raise ValueError("invalid password migration target")
    columns = inspect(connection).get_columns(table_name)
    if not any(c["name"] == "db_password" and isinstance(c["type"], Text) for c in columns):
        raise ValueError("expand password column before migration")
    return tables[table_name]


def migrate_batch(connection, cipher, run_id, *, table_name, after_id=0,
                  batch_size=100, allow_plaintext=False, dry_run=True):
    validate_run(run_id, batch_size)
    table = target(connection, table_name)
    query = select(table).where(table.c.id > after_id).order_by(table.c.id).limit(batch_size)
    if not dry_run:
        query = query.with_for_update()
    rows = connection.execute(query).all()
    changed = 0
    for row in rows:
        before = row.db_password
        if before is None:
            continue
        plaintext = cipher.decrypt(before, allow_plaintext=allow_plaintext)
        if before.startswith("enc:v2:" + cipher.active_kid + ":"):
            continue
        replacement = cipher.encrypt(plaintext)
        if cipher.decrypt(replacement) != plaintext:
            raise SecretStorageError()
        if not dry_run:
            connection.execute(insert(journal).values(
                run_id=run_id, resource_table=table_name, row_id=row.id,
                before_encrypted=cipher.encrypt(json.dumps(before)), after_value=replacement))
            result = connection.execute(update(table).where(and_(
                table.c.id == row.id, table.c.db_password == before)).values(db_password=replacement))
            if result.rowcount != 1:
                raise MigrationConflict()
        changed += 1
    return {"scanned": len(rows), "changed": changed,
            "next_id": rows[-1].id if rows else after_id, "dry_run": dry_run}


def rollback_batch(connection, cipher, run_id, *, table_name, after_id=0,
                   batch_size=100, dry_run=True):
    validate_run(run_id, batch_size)
    table = target(connection, table_name)
    rows = connection.execute(select(journal).where(and_(
        journal.c.run_id == run_id, journal.c.resource_table == table_name,
        journal.c.row_id > after_id)).order_by(journal.c.row_id).limit(batch_size)).all()
    changed = 0
    for row in rows:
        try:
            before = json.loads(cipher.decrypt(row.before_encrypted))
            if not isinstance(before, str):
                raise ValueError()
        except (ValueError, TypeError):
            raise SecretStorageError() from None
        query = select(table).where(table.c.id == row.row_id)
        if not dry_run:
            query = query.with_for_update()
        current = connection.execute(query).first()
        if current and current.db_password == before:
            continue
        if not current or current.db_password != row.after_value:
            raise MigrationConflict()
        if not dry_run:
            result = connection.execute(update(table).where(and_(
                table.c.id == row.row_id, table.c.db_password == row.after_value)).values(db_password=before))
            if result.rowcount != 1:
                raise MigrationConflict()
        changed += 1
    return {"scanned": len(rows), "changed": changed,
            "next_id": rows[-1].row_id if rows else after_id, "dry_run": dry_run}
