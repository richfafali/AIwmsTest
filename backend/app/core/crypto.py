"""简单加密工具（用于敏感配置项，无外部依赖）"""
import base64
import hashlib
import os

_SECRET = os.environ.get("SECRET_KEY", "wms-smart-testing-platform-secret-2026")


def _xor_key(data: bytes, key: bytes) -> bytes:
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))


def encrypt(plaintext: str) -> str:
    """加密明文，返回 enc: 前缀的 base64 字符串"""
    key = hashlib.sha256(_SECRET.encode()).digest()
    encrypted = _xor_key(plaintext.encode("utf-8"), key)
    return "enc:" + base64.b64encode(encrypted).decode("utf-8")


def decrypt(ciphertext: str) -> str:
    """解密，若非加密格式则原样返回"""
    if not ciphertext or not ciphertext.startswith("enc:"):
        return ciphertext
    key = hashlib.sha256(_SECRET.encode()).digest()
    encrypted = base64.b64decode(ciphertext[4:])
    return _xor_key(encrypted, key).decode("utf-8")
