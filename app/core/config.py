from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Smart Delivery Management System"
    database_url: str = "sqlite:///./sdms.db"
    llm_api_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    upload_dir: Path = Path("uploads")
    max_proof_size_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=30, gt=0)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
