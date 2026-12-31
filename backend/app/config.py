"""Explicit environment configuration, validated before database imports."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from .startup_policy import validate_settings
from .startup_policy import ConfigurationError
from .secret_source import mounted_secrets


class Settings(BaseSettings):
    APP_ENV: str = ""
    DB_URL: str = ""
    SECRET_KEY: str = ""
    DB_URL_FILE: str = ""
    SECRET_KEY_FILE: str = ""
    DATA_KEYRING: str = ""
    DATA_KEYRING_FILE: str = ""
    DATA_ACTIVE_KID: str = ""
    LEGACY_DATA_KEY: str = ""
    LEGACY_DATA_KEY_FILE: str = ""
    CORS_ORIGINS: str = "[]"
    APP_PORT: int = 8181
    AUTO_INIT: bool = False
    SCHEDULER_ENABLED: bool = False

    @property
    def cors_origins_list(self):
        return validate_settings(self)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, env_settings,
                                   dotenv_settings, file_secret_settings):
        def combined():
            values = dotenv_settings()
            values.update(env_settings())
            values.update(init_settings())
            return mounted_secrets(values)
        return (combined,)


try:
    settings = Settings()
except ConfigurationError:
    raise
except (ValueError, OSError):
    raise ConfigurationError("invalid configuration: settings") from None
validate_settings(settings)
