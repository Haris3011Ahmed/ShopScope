"""Shared fixtures.

* The C++ engine is compiled once per test run (with AddressSanitizer where the
  compiler supports it, so memory errors and leaks fail the tests).
* Tests marked `postgres` run against TEST_DATABASE_URL and are skipped without it.
  They connect as a role that is not a superuser, with row-level security
  switched on exactly as the migration does, so the policies are really tested.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENGINE_SOURCES = sorted(str(p) for p in (ROOT / "app" / "engine").glob("*.cpp"))


def _compile_engine(target: Path) -> Path:
    compiler = shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        pytest.exit("g++ is required to build the C++ engine for the tests", returncode=2)
    base = [compiler, "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror", *ENGINE_SOURCES, "-o", str(target)]
    sanitized = base[:1] + ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"] + base[1:]
    if subprocess.run(sanitized, capture_output=True).returncode != 0:
        subprocess.run(base, check=True)
    return target


@pytest.fixture(scope="session", autouse=True)
def engine_binary(tmp_path_factory):
    binary = _compile_engine(tmp_path_factory.mktemp("engine") / "ssengine")
    os.environ["SSENGINE_PATH"] = str(binary)
    # Any sanitizer report makes the engine exit non-zero, which the service treats as a failure.
    os.environ.setdefault("ASAN_OPTIONS", "detect_leaks=1:abort_on_error=0:exitcode=86")
    os.environ.setdefault("UBSAN_OPTIONS", "halt_on_error=1:exitcode=87")
    yield binary


class PostgresConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    WTF_CSRF_ENABLED = False
    ENABLE_DEMO_LOGIN = False
    BUSINESS_TIMEZONE = "Asia/Karachi"
    CRON_SECRET = "cron-test-secret"
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}


RLS_TEST_ROLE = "shopscope_rls_test"


def make_store(code="STORE1", name="Test Store", currency="PKR", timezone="Asia/Karachi"):
    """Create a store (the current app context's database) and return it."""
    from app.extensions import db
    from app.models import Business
    store = Business(code=code, name=name, business_type="General Store", country="PK",
                     currency=currency, timezone=timezone)
    db.session.add(store)
    db.session.commit()
    return store


def _prepare_rls_role(url):
    """A login-less role the tests switch to, so row-level security is not bypassed."""
    from sqlalchemy import create_engine, text
    engine = create_engine(url)
    with engine.begin() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": RLS_TEST_ROLE}).first()
        if not exists:
            conn.execute(text(f"CREATE ROLE {RLS_TEST_ROLE} NOLOGIN NOSUPERUSER NOBYPASSRLS"))
        conn.execute(text(f"GRANT USAGE, CREATE ON SCHEMA public TO {RLS_TEST_ROLE}"))
    engine.dispose()


def _postgres_url():
    url = os.getenv("TEST_DATABASE_URL", "")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


@pytest.fixture()
def pg_app():
    url = _postgres_url()
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    from app import create_app
    from app.extensions import db

    from sqlalchemy import text
    from app.tenancy import TENANT_TABLES, rls_statements, set_current_business

    _prepare_rls_role(url)
    options = {"pool_pre_ping": True, "connect_args": {"options": f"-c role={RLS_TEST_ROLE}"}}
    config = type("Config", (PostgresConfig,), {"SQLALCHEMY_DATABASE_URI": url, "SQLALCHEMY_ENGINE_OPTIONS": options})
    app = create_app(config)
    with app.app_context():
        db.drop_all()
        db.create_all()
        with db.engine.begin() as conn:
            for table in TENANT_TABLES:
                for statement in rls_statements(table):
                    conn.execute(text(statement))
        yield app
        set_current_business(None)
        db.session.remove()
        db.drop_all()
