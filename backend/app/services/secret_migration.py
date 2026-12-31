"""Offline, transactional environment-variable rewrap with encrypted undo data.

The caller owns commit/rollback. No automatic DDL, application startup hooks,
plaintext logs, or real-data execution. Password columns are not covered here.
"""
import json
import re

from sqlalchemy import BigInteger, Column, Integer, MetaData, String, Table, Text, and_, insert, select, update

from ..core.crypto import SecretStorageError

metadata = MetaData()
variables = Table("env_variables", metadata,
                  Column("id", BigInteger, primary_key=True), Column("var_key", String(64)),
                  Column("var_value", Text), Column("var_type", String(16)),
                  Column("is_encrypted", Integer))
# Provision explicitly with an offline migration identity, never the runtime user.
journal = Table("secret_rewrap_journal", metadata,
                Column("run_id", String(64), primary_key=True),
                Column("row_id", BigInteger, primary_key=True),
                Column("before_encrypted", Text, nullable=False),
                Column("after_value", Text, nullable=False))


class MigrationConflict(ValueError):
    def __init__(self):
        super().__init__("secret migration conflict; transaction must be rolled back")


def validate_run(run_id, batch_size):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id) or not 1 <= batch_size <= 1000:
        raise ValueError("invalid migration options")


def sensitive(row):
    return bool(row.is_encrypted or row.var_type == "secret" or re.search(
        r"password|passwd|secret|token|authorization|cookie|api[_-]?key", row.var_key, re.I))


def migrate_batch(connection, cipher, run_id, *, after_id=0, batch_size=100,
                  allow_plaintext=False, dry_run=True):
    validate_run(run_id, batch_size)
    query = select(variables).where(variables.c.id > after_id).order_by(variables.c.id).limit(batch_size)
    if not dry_run:
        query = query.with_for_update()
    rows = connection.execute(query).all()
    changed = 0
    for row in rows:
        if not sensitive(row):
            continue
        plaintext = cipher.decrypt(row.var_value, allow_plaintext=allow_plaintext)
        if (row.var_value.startswith("enc:v2:" + cipher.active_kid + ":")
                and row.is_encrypted == 1 and row.var_type == "secret"):
            continue
        replacement = cipher.encrypt(plaintext)
        if cipher.decrypt(replacement) != plaintext:
            raise SecretStorageError()
        if not dry_run:
            original = json.dumps([row.var_value, row.var_type, row.is_encrypted])
            # The undo copy is authenticated/encrypted even for legacy plaintext.
            connection.execute(insert(journal).values(run_id=run_id, row_id=row.id,
                               before_encrypted=cipher.encrypt(original), after_value=replacement))
            result = connection.execute(update(variables).where(and_(
                variables.c.id == row.id, variables.c.var_value == row.var_value,
                variables.c.var_type == row.var_type, variables.c.is_encrypted == row.is_encrypted
            )).values(var_value=replacement, var_type="secret", is_encrypted=1))
            if result.rowcount != 1:
                raise MigrationConflict()
        changed += 1
    return {"scanned": len(rows), "changed": changed,
            "next_id": rows[-1].id if rows else after_id, "dry_run": dry_run}


def rollback_batch(connection, cipher, run_id, *, after_id=0, batch_size=100, dry_run=True):
    validate_run(run_id, batch_size)
    rows = connection.execute(select(journal).where(and_(journal.c.run_id == run_id,
                              journal.c.row_id > after_id))
                              .order_by(journal.c.row_id).limit(batch_size)).all()
    changed = 0
    for row in rows:
        try:
            before = json.loads(cipher.decrypt(row.before_encrypted))
            if (not isinstance(before, list) or len(before) != 3
                    or not isinstance(before[0], str) or not isinstance(before[1], str)
                    or before[2] not in (0, 1)):
                raise ValueError()
        except (ValueError, TypeError):
            raise SecretStorageError() from None
        query = select(variables).where(variables.c.id == row.row_id)
        if not dry_run:
            query = query.with_for_update()
        current = connection.execute(query).first()
        if current and (current.var_value, current.var_type, current.is_encrypted) == tuple(before):
            continue  # Idempotent retry after an already committed rollback batch.
        if (not current or current.var_value != row.after_value
                or current.var_type != "secret" or current.is_encrypted != 1):
            raise MigrationConflict()
        if not dry_run:
            result = connection.execute(update(variables).where(and_(
                variables.c.id == row.row_id, variables.c.var_value == row.after_value,
                variables.c.var_type == "secret", variables.c.is_encrypted == 1
            )).values(var_value=before[0], var_type=before[1], is_encrypted=before[2]))
            if result.rowcount != 1:
                raise MigrationConflict()
        changed += 1
    return {"scanned": len(rows), "changed": changed,
            "next_id": rows[-1].row_id if rows else after_id, "dry_run": dry_run}
