"""Side-effect-free startup policy; errors never include configuration values."""
import json
from urllib.parse import urlsplit
from uuid import uuid4


class ConfigurationError(ValueError):
    def __init__(self, message):
        self.trace_id = uuid4().hex
        super().__init__(message + " trace_id=" + self.trace_id)


def validate_settings(config):
    def reject(field):
        raise ConfigurationError("invalid configuration: " + field)

    if config.APP_ENV not in {"development", "test", "production"}:
        reject("APP_ENV")
    if not config.DB_URL:
        reject("DB_URL")
    if len(config.SECRET_KEY) < 32 or len(set(config.SECRET_KEY)) < 8:
        reject("SECRET_KEY")
    keyring = getattr(config, "DATA_KEYRING", "")
    kid = getattr(config, "DATA_ACTIVE_KID", "")
    if config.APP_ENV == "production" or keyring or kid:
        from .core.crypto import SecretCipher, SecretStorageError
        try:
            SecretCipher(keyring, kid, getattr(config, "LEGACY_DATA_KEY", ""))
        except SecretStorageError:
            reject("DATA_KEYRING/DATA_ACTIVE_KID")
    try:
        origins = json.loads(config.CORS_ORIGINS)
        if not isinstance(origins, list) or not origins:
            reject("CORS_ORIGINS")
        for origin in origins:
            if not isinstance(origin, str):
                reject("CORS_ORIGINS")
            parsed = urlsplit(origin)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username or parsed.password or parsed.query
                    or parsed.fragment or parsed.path or "*" in origin
                    or "\\" in origin or any(character.isspace() for character in origin)
                    or (parsed.port is not None and not 1 <= parsed.port <= 65535)):
                reject("CORS_ORIGINS")
            if config.APP_ENV == "production" and parsed.scheme != "https":
                reject("CORS_ORIGINS")
    except (ValueError, TypeError):
        reject("CORS_ORIGINS")
    if config.APP_ENV == "production":
        if config.AUTO_INIT:
            reject("AUTO_INIT")
        try:
            database = urlsplit(config.DB_URL)
            if (database.scheme != "mysql+pymysql" or not database.hostname
                    or not database.username or not database.password
                    or database.username.lower() in {"root", "admin"}
                    or database.password.lower() in {"root", "password", "changeme"}
                    or not database.path.strip("/")):
                reject("DB_URL")
        except ValueError:
            reject("DB_URL")
    if config.APP_ENV == "test":
        if config.SCHEDULER_ENABLED:
            reject("SCHEDULER_ENABLED")
        if config.AUTO_INIT:
            reject("AUTO_INIT")
    return origins
