"""安全工具：密码哈希 + Token 生成/验证（无额外依赖）"""
import hashlib
import hmac
import json
import base64
import time
from ..config import settings
import secrets

SECRET_KEY = settings.SECRET_KEY
TOKEN_EXPIRE_HOURS = 2  # token 有效期 2 小时


def hash_password(password: str) -> str:
    """PBKDF2-SHA256 密码哈希"""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    """验证密码"""
    try:
        salt, stored_hash = hashed.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000)
        return hmac.compare_digest(dk.hex(), stored_hash)
    except Exception:
        return False


def create_token(user_id: int, username: str, auth_version: int = 0) -> str:
    """生成 HMAC 签名的 token"""
    payload = {
        "user_id": user_id,
        "username": username,
        "auth_version": auth_version,
        "exp": int(time.time()) + TOKEN_EXPIRE_HOURS * 3600,
    }
    payload_bytes = json.dumps(payload).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("utf-8")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_token(token: str) -> dict:
    """验证 token，返回 payload 或 None"""
    try:
        payload_b64, sig = token.split(".")
        expected_sig = hmac.new(
            SECRET_KEY.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None
