"""应用配置 - 从 .env 读取"""
from pydantic import BaseSettings
from typing import List
import json


class Settings(BaseSettings):
    DB_URL: str = "mysql+pymysql://root:root@127.0.0.1:3307/wms_test?charset=utf8mb4"
    CORS_ORIGINS: str = '["http://localhost:5173"]'
    APP_PORT: int = 8000

    @property
    def cors_origins_list(self) -> List[str]:
        try:
            return json.loads(self.CORS_ORIGINS)
        except Exception:
            return ["http://localhost:5173"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
