from app import create_app

class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    ENABLE_DEMO_LOGIN = True
    WTF_CSRF_ENABLED = False


def test_login_page_renders():
    client = create_app(TestConfig).test_client()
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Make every" in response.data
    assert b"Your store awaits." in response.data


def test_demo_login_redirects_to_analytics():
    client = create_app(TestConfig).test_client()
    response = client.post("/demo-login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    landing = client.get(response.headers["Location"], follow_redirects=True)
    assert landing.request.path == "/analytics"


def test_protected_page_redirects_to_login():
    client = create_app(TestConfig).test_client()
    response = client.get("/inventory")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
