import os

DEV_SECRET_KEY = "local-development-only-change-me"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or DEV_SECRET_KEY
    DATABASE_URL = os.getenv("DATABASE_URL", "")
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgres://"):]
    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]
    SQLALCHEMY_DATABASE_URI = DATABASE_URL or "sqlite:///shopscope-local.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True, "pool_size": 1, "max_overflow": 0}
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    ENABLE_DEMO_LOGIN = os.getenv("ENABLE_DEMO_LOGIN", "false").lower() == "true"
    # Store code whose data the read-only guest demo shows.
    DEMO_STORE_CODE = os.getenv("DEMO_STORE_CODE", "")
    # Each store sets its own time zone at signup. This one is only used for the
    # first store that the stores migration creates from existing data.
    BUSINESS_TIMEZONE = os.getenv("BUSINESS_TIMEZONE", "Asia/Karachi")
    # Shared secret for the scheduled engine run (/cron/engine). Unset = the route is disabled.
    CRON_SECRET = os.getenv("CRON_SECRET", "")
