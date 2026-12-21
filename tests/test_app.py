from app import create_app
from app.extensions import db

class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    ENABLE_DEMO_LOGIN = True
    DEMO_STORE_CODE = "DEMO22"
    WTF_CSRF_ENABLED = False


def _test_client():
    from tests.conftest import make_store
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        make_store("DEMO22", "Demo Store")
    return app.test_client()


def test_login_page_renders():
    client = _test_client()
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Make every" in response.data
    assert b"Use your store code, username and password." in response.data


def test_demo_login_redirects_to_analytics():
    client = _test_client()
    response = client.post("/demo-login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    landing = client.get(response.headers["Location"], follow_redirects=True)
    assert landing.request.path == "/analytics"


def test_protected_page_redirects_to_login():
    client = _test_client()
    response = client.get("/inventory")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def _demo_client():
    client = _test_client()
    client.post("/demo-login")
    return client


def test_demo_session_cannot_create_staff_accounts():
    from app.models import User
    client = _demo_client()
    response = client.post("/staff", data={
        "username": "intruder", "full_name": "Intruder", "password": "password123", "role": "owner",
    })
    assert response.status_code == 302
    with client.application.app_context():
        from app.extensions import db
        from app.tenancy import all_stores
        with all_stores():
            assert db.session.query(User).count() == 0


def test_demo_session_cannot_run_importer():
    client = _demo_client()
    response = client.post("/import", data={"confirm_replace": "yes"})
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_demo_session_writes_redirect_but_ai_stays_open():
    client = _demo_client()
    response = client.post("/inventory/categories", data={"name": "X"})
    assert response.status_code == 302
    # AI endpoints remain available to the read-only demo.
    response = client.post("/api/ai/chat", json={})
    assert response.status_code == 400


def test_demo_cookie_stops_working_when_demo_is_disabled():
    client = _demo_client()
    client.application.config["ENABLE_DEMO_LOGIN"] = False
    response = client.get("/inventory")
    assert response.headers["Location"].endswith("/login")


def _deployed_config():
    from config import Config, DEV_SECRET_KEY

    class Deployed(Config):
        SECRET_KEY = DEV_SECRET_KEY
        SQLALCHEMY_DATABASE_URI = "postgresql+psycopg://user:pw@db.invalid/shopscope"
        SQLALCHEMY_ENGINE_OPTIONS = {}

    return Deployed


def test_production_refuses_to_start_without_secret_key(monkeypatch):
    import pytest

    monkeypatch.setenv("VERCEL_ENV", "production")
    Deployed = _deployed_config()
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(Deployed)
    Deployed.SECRET_KEY = "a-real-secret"
    assert create_app(Deployed).config["SECRET_KEY"] == "a-real-secret"


def test_preview_without_secret_key_boots_with_random_key(monkeypatch):
    from config import DEV_SECRET_KEY

    monkeypatch.setenv("VERCEL_ENV", "preview")
    app = create_app(_deployed_config())
    assert app.config["SECRET_KEY"] != DEV_SECRET_KEY
    assert len(app.config["SECRET_KEY"]) >= 32
    assert app.test_client().get("/login").status_code == 200


def test_deployment_without_database_url_fails_clearly(monkeypatch):
    import pytest

    monkeypatch.setenv("VERCEL_ENV", "preview")
    Deployed = _deployed_config()
    Deployed.SECRET_KEY = "a-real-secret"
    Deployed.SQLALCHEMY_DATABASE_URI = "sqlite:///shopscope-local.db"
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_app(Deployed)


def test_public_static_matches_app_static():
    """Vercel serves /static from public/static, so it must be an exact copy of app/static."""
    from filecmp import dircmp
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]

    def differences(cmp):
        found = cmp.left_only + cmp.right_only + cmp.diff_files
        for sub in cmp.subdirs.values():
            found += differences(sub)
        return found

    assert differences(dircmp(root / "app" / "static", root / "public" / "static")) == []
