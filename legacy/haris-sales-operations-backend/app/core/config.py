"""Settings read from the .env file (database address, secrets, ...).

Never hardcode passwords or secrets anywhere else. Import `settings` from here.
Always run commands from inside the `backend/` folder so ".env" is found.
"""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str = ""
    jwt_secret: str = "change-this-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8
    upload_dir: str = "uploads"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_async_database_url(cls, value: str) -> str:
        if isinstance(value, str):
            if value.startswith("postgres://"):
                value = "postgresql+asyncpg://" + value[len("postgres://") :]
            elif value.startswith("postgresql://") and "+asyncpg" not in value:
                value = "postgresql+asyncpg://" + value[len("postgresql://") :]
            # asyncpg expects `ssl=require` rather than libpq's `sslmode=require`
            value = value.replace("sslmode=require", "ssl=require")
            value = value.replace("&channel_binding=require", "").replace("?channel_binding=require&", "?").replace("?channel_binding=require", "")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
