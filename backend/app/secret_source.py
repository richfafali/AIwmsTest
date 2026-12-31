"""Read secret mounts without returning values in diagnostics."""
from pathlib import Path
import stat
from .startup_policy import ConfigurationError


def mounted_secrets(values):
    result = dict(values)
    for field in ("DB_URL", "SECRET_KEY", "DATA_KEYRING", "LEGACY_DATA_KEY"):
        path = result.pop(field + "_FILE", "")
        if not path:
            continue
        if result.get(field):
            raise ConfigurationError("conflicting configuration: " + field)
        try:
            if not stat.S_ISREG(Path(path).stat().st_mode):
                raise ValueError()
            with Path(path).open("rb") as stream:
                raw = stream.read(65537)
            if len(raw) > 65536:
                raise ValueError()
            value = raw.decode("utf-8").rstrip("\r\n")
            if not value or "\x00" in value:
                raise ValueError()
        except (OSError, ValueError):
            raise ConfigurationError("invalid configuration: " + field + "_FILE") from None
        result[field] = value
    return result
