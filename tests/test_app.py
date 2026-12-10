from app import create_app
from app.extensions import db

class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    ENABLE_DEMO_LOGIN = True
    WTF_CSRF_ENABLED = False


def _test_client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
    return app.test_client()


def test_login_page_renders():
    client = _test_client()
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Make every" in response.data
    assert b"Your store awaits." in response.data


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
