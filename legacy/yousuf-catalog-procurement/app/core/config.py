"""Settings read from the .env file (database address, secrets, ...).

Never hardcode passwords or secrets anywhere else. Import `settings` from here.
Always run commands from inside the `backend/` folder so ".env" is found.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    test_database_url: str
    jwt_secret: str = "change-this-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 8
    upload_dir: str = "uploads"


settings = Settings()
