"""Database password boundary: encrypted writes, explicit legacy plaintext reads.

Only internal ORM consumers receive plaintext. API DTOs must mask this field.
The v1 reader remains in SecretCipher; never silently recover failed ciphertext.
"""
from fastapi import HTTPException
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from .crypto import configured_cipher

MASK = "******"


class StoredPassword(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return configured_cipher().encrypt(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        # These two columns historically stored plaintext. This is the only
        # runtime plaintext bridge; encrypted prefixes still fail closed.
        return configured_cipher().decrypt(value, allow_plaintext=True)


def password_write(data, *, creating=False, nullable=True):
    """Mask means retain on update, never a new password. Null is explicit."""
    if data.get("db_password") == MASK:
        if creating:
            raise HTTPException(422)
        data.pop("db_password")
    if not nullable and "db_password" in data and data["db_password"] is None:
        raise HTTPException(422)
    return data
