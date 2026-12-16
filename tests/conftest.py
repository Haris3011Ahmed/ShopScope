"""Shared fixtures.

* The C++ engine is compiled once per test run (with AddressSanitizer where the
  compiler supports it, so memory errors and leaks fail the tests).
* Tests marked `postgres` run against TEST_DATABASE_URL and are skipped without it.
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

    config = type("Config", (PostgresConfig,), {"SQLALCHEMY_DATABASE_URI": url})
    app = create_app(config)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
