"""Development-only empty schema initialization; no demo accounts or external targets."""
from .config import settings
from .database import engine, Base
from . import models  # Register all model metadata before create_all.


def init_db():
    if settings.APP_ENV != "development":
        raise RuntimeError("schema initialization is only available in development")
    Base.metadata.create_all(bind=engine)


def init_and_seed():
    """Legacy entry point retained; never seed credentials, tasks or business data."""
    init_db()
