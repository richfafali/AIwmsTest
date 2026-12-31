"""Authenticated configuration storage with explicit, read-only legacy support.

Legacy storage has no authentication. A successful decode does not prove the
key is correct; verify a trusted sample before migrating real data.
"""
import base64
import binascii
import hashlib
import json
import re

from cryptography.fernet import Fernet, InvalidToken


class SecretStorageError(ValueError):
    def __init__(self):
        super().__init__("sensitive configuration unavailable")


class SecretCipher:
    def __init__(self, keyring, active_kid, legacy_key=""):
        try:
            keys = json.loads(keyring) if isinstance(keyring, str) else keyring
            if not isinstance(keys, dict) or not keys or active_kid not in keys:
                raise ValueError()
            self.keys = {}
            for kid, value in keys.items():
                if not isinstance(kid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", kid):
                    raise ValueError()
                if not isinstance(value, str):
                    raise ValueError()
                self.keys[kid] = Fernet(value.encode("ascii"))
            if not isinstance(legacy_key, str):
                raise ValueError()
        except (ValueError, TypeError, UnicodeError, binascii.Error):
            raise SecretStorageError() from None
        self.active_kid = active_kid
        self.legacy_key = legacy_key

    def encrypt(self, plaintext):
        if not isinstance(plaintext, str):
            raise SecretStorageError()
        # Authenticate the identifier too, including accidental duplicate keys.
        payload = json.dumps([self.active_kid, plaintext], ensure_ascii=False).encode("utf-8")
        token = self.keys[self.active_kid].encrypt(payload).decode("ascii")
        return "enc:v2:" + self.active_kid + ":" + token

    def decrypt(self, value, *, allow_plaintext=False):
        if not isinstance(value, str):
            raise SecretStorageError()
        if value.startswith("enc:v2:"):
            try:
                _, _, kid, token = value.split(":", 3)
                payload = json.loads(self.keys[kid].decrypt(token.encode("ascii")))
                if (not isinstance(payload, list) or len(payload) != 2
                        or payload[0] != kid or not isinstance(payload[1], str)):
                    raise ValueError()
                return payload[1]
            except (ValueError, KeyError, TypeError, UnicodeError, InvalidToken):
                raise SecretStorageError() from None
        if value.startswith("enc:"):
            # Exact old storage reader only. Never writes this format and never
            # infers a key from signing configuration or a built-in constant.
            if not self.legacy_key:
                raise SecretStorageError()
            try:
                raw = base64.b64decode(value[4:], validate=True)
                key = hashlib.sha256(self.legacy_key.encode()).digest()
                return bytes(b ^ key[i % len(key)] for i, b in enumerate(raw)).decode("utf-8")
            except (ValueError, UnicodeError, binascii.Error):
                raise SecretStorageError() from None
        if allow_plaintext:
            return value
        raise SecretStorageError()


def configured_cipher():
    from ..config import settings
    return SecretCipher(settings.DATA_KEYRING, settings.DATA_ACTIVE_KID, settings.LEGACY_DATA_KEY)


def encrypt(plaintext: str) -> str:
    return configured_cipher().encrypt(plaintext)


def decrypt(ciphertext: str) -> str:
    return configured_cipher().decrypt(ciphertext)
