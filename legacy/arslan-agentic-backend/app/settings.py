from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    shopscope_api_url: str = "http://localhost:8000/api"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    port: int = 8010
    max_history_messages: int = 20
    request_timeout_seconds: float = 20

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("shopscope_api_url", mode="before")
    @classmethod
    def default_local_shopscope_api(cls, value: str | None) -> str:
        return value.strip() if isinstance(value, str) and value.strip() else "http://localhost:8000/api"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
