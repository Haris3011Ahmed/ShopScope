"""Multiple stores: signup, store-code login, per-store usernames and data isolation.

Runs against PostgreSQL (TEST_DATABASE_URL) as a non-superuser role with
row-level security switched on, so both isolation layers are exercised.
"""
import io
import re

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.extensions import db
from app.models import Business, Category, Product, User
from app.services.user_service import create_user
from app.tenancy import TenantError, all_stores, set_current_business, tenant_scope
from tests.conftest import make_store

SIGNUP = {
    "store_name": "Green Valley Mart", "business_type": "Grocery / Supermarket", "country": "PK",
    "city": "Lahore", "currency": "PKR", "timezone": "Asia/Karachi", "phone": "+92 300 1234567",
    "starter_categories": "yes", "full_name": "Ayesha Khan", "username": "ayesha",
    "password": "valley-pass-1", "password_confirm": "valley-pass-1",
}


def _store_with(code, username, password, product_name):
    store = make_store(code, f"Store {code}")
    with tenant_scope(store.id):
        create_user(db.session, {"username": username, "full_name": username.title(),
                                 "password": password, "role": "owner"})
        category = Category(name="General")
        db.session.add(category)
        db.session.flush()
        db.session.add(Product(name=product_name, category_id=category.id, cost_price=10, sell_price=15,
                               stock_quantity=4))
        db.session.commit()
    return store


def _login(client, code, username, password):
    return client.post("/login", data={"store_code": code, "username": username, "password": password})


@pytest.fixture()
def two_stores(pg_app):
    a = _store_with("AAAA22", "ali", "alpha-pass-1", "Alpha Tea")
    b = _store_with("BBBB33", "ali", "bravo-pass-1", "Bravo Soap")
    ids = a.id, b.id
    db.session.expunge_all()
    return ids


def test_signup_creates_store_owner_and_starter_categories(pg_app):
    client = pg_app.test_client()
    page = client.get("/signup")
    assert page.status_code == 200 and b"Grocery / Supermarket" in page.data and b"Asia/Karachi" in page.data
    response = client.post("/signup", data=SIGNUP)
    assert response.status_code == 302 and response.headers["Location"].endswith("/signup/done")
    done = client.get("/signup/done")
    code = re.search(rb'id="store-code">([A-Z0-9]{6})<', done.data).group(1).decode()

    with all_stores():
        store = db.session.execute(select(Business).where(Business.code == code)).scalar_one()
        assert (store.name, store.city, store.currency) == ("Green Valley Mart", "Lahore", "PKR")
        owner = db.session.execute(select(User).where(User.business_id == store.id)).scalar_one()
        assert (owner.username, owner.role, owner.must_change_password) == ("ayesha", "owner", False)
        categories = db.session.execute(select(Category.name).where(Category.business_id == store.id)).scalars().all()
        assert "Dairy" in categories and len(categories) == 8

    landing = _login(client, code.lower(), "ayesha", "valley-pass-1")
    assert landing.status_code == 302
    analytics = client.get("/analytics")
    assert analytics.status_code == 200 and code.encode() in analytics.data


@pytest.mark.parametrize("change, message", [
    ({"password_confirm": "different-1"}, b"do not match"),
    ({"business_type": "Spaceships"}, b"kind of store"),
    ({"currency": "XXX"}, b"Choose a currency"),
    ({"username": "has space"}, b"without spaces"),
    ({"password": "short", "password_confirm": "short"}, b"at least 8"),
])
def test_signup_rejects_bad_answers(pg_app, change, message):
    response = pg_app.test_client().post("/signup", data={**SIGNUP, **change})
    assert response.status_code == 400 and message in response.data
    with all_stores():
        assert db.session.execute(select(Business)).first() is None


def test_signup_honeypot_creates_nothing(pg_app):
    response = pg_app.test_client().post("/signup", data={**SIGNUP, "website": "http://spam.example"})
    assert response.status_code == 302
    assert db.session.execute(select(Business)).first() is None


def test_same_username_in_two_stores_signs_into_the_right_store(pg_app, two_stores):
    client = pg_app.test_client()
    assert _login(client, "AAAA22", "ali", "bravo-pass-1").status_code == 401  # B's password at store A
    assert _login(client, "ZZZZ99", "ali", "alpha-pass-1").status_code == 401  # unknown store code
    assert _login(client, "AAAA22", "ali", "alpha-pass-1").status_code == 302
    catalog = client.get("/inventory").data
    assert b"Alpha Tea" in catalog and b"Bravo Soap" not in catalog

    other = pg_app.test_client()
    assert _login(other, "bbbb33", "ali", "bravo-pass-1").status_code == 302
    catalog = other.get("/inventory").data
    assert b"Bravo Soap" in catalog and b"Alpha Tea" not in catalog


def test_rows_of_another_store_cannot_be_read_or_changed(pg_app, two_stores):
    a_id, b_id = two_stores
    with tenant_scope(a_id):
        alpha = db.session.execute(select(Product)).scalar_one()
        alpha_id = alpha.id
    db.session.expunge_all()
    with tenant_scope(b_id):
        assert db.session.get(Product, alpha_id) is None
        assert [p.name for p in db.session.execute(select(Product)).scalars()] == ["Bravo Soap"]
        # Bulk statements are filtered too.
        db.session.execute(Product.__table__.update().values(sell_price=0))  # core: only RLS applies
        db.session.commit()
        with pytest.raises(TenantError):
            db.session.add(Product(name="Sneaky", category_id=1, sell_price=1, business_id=a_id))
            db.session.flush()
        db.session.rollback()
    with tenant_scope(a_id):
        assert db.session.get(Product, alpha_id).sell_price == 15


def test_row_level_security_blocks_raw_sql_across_stores(pg_app, two_stores):
    a_id, b_id = two_stores
    with tenant_scope(b_id):
        assert db.session.execute(text("SELECT count(*) FROM products")).scalar_one() == 1
        assert db.session.execute(text("SELECT count(*) FROM users")).scalar_one() == 1
        with pytest.raises(DBAPIError, match="row-level security"):
            db.session.execute(text("UPDATE products SET business_id = :a"), {"a": a_id})
        db.session.rollback()
    set_current_business(None)
    assert db.session.execute(text("SELECT count(*) FROM products")).scalar_one() == 0
    db.session.rollback()
    with all_stores():
        assert db.session.execute(text("SELECT count(*) FROM products")).scalar_one() == 2


def test_catalog_import_replaces_only_this_store(pg_app, two_stores):
    a_id, b_id = two_stores
    client = pg_app.test_client()
    _login(client, "AAAA22", "ali", "alpha-pass-1")
    csv = b"name,category,cost_price,sell_price,stock_quantity,min_threshold\nNew Rice,Grains,100,120,5,1\n"
    response = client.post("/import", data={"confirm_replace": "yes", "file": (io.BytesIO(csv), "catalog.csv")},
                           content_type="multipart/form-data")
    assert response.status_code == 200
    with tenant_scope(a_id):
        assert [p.name for p in db.session.execute(select(Product)).scalars()] == ["New Rice"]
    with tenant_scope(b_id):
        assert [p.name for p in db.session.execute(select(Product)).scalars()] == ["Bravo Soap"]
        assert [c.name for c in db.session.execute(select(Category)).scalars()] == ["General"]


def test_staff_get_a_temporary_password_and_must_change_it(pg_app, two_stores):
    owner = pg_app.test_client()
    _login(owner, "AAAA22", "ali", "alpha-pass-1")
    created = owner.post("/staff", data={"username": "sara", "full_name": "Sara", "password": "temp-pass-1",
                                         "role": "cashier"}, follow_redirects=True)
    assert b"AAAA22" in created.data and b"temporary" in created.data
    # The same username is free in the other store.
    other_owner = pg_app.test_client()
    _login(other_owner, "BBBB33", "ali", "bravo-pass-1")
    other_owner.post("/staff", data={"username": "sara", "full_name": "Other Sara", "password": "temp-pass-2",
                                     "role": "cashier"})

    staff = pg_app.test_client()
    response = _login(staff, "AAAA22", "sara", "temp-pass-1")
    assert response.headers["Location"].endswith("/account/password")
    assert staff.get("/pos").headers["Location"].endswith("/account/password")
    bad = staff.post("/account/password", data={"current_password": "wrong", "new_password": "my-own-pass",
                                                "new_password_confirm": "my-own-pass"})
    assert b"not correct" in bad.data
    changed = staff.post("/account/password", data={"current_password": "temp-pass-1",
                                                    "new_password": "my-own-pass",
                                                    "new_password_confirm": "my-own-pass"})
    assert changed.status_code == 302
    assert staff.get("/pos").status_code == 200
    assert _login(pg_app.test_client(), "AAAA22", "sara", "my-own-pass").headers["Location"].endswith("/")
    with all_stores():
        names = db.session.execute(select(User.full_name).where(User.username == "sara")
                                   .order_by(User.business_id)).scalars().all()
    assert names == ["Sara", "Other Sara"]


def test_store_settings_change_currency_and_need_an_owner(pg_app, two_stores):
    a_id, _ = two_stores
    client = pg_app.test_client()
    _login(client, "AAAA22", "ali", "alpha-pass-1")
    response = client.post("/store", data={"store_name": "Alpha Traders", "business_type": "Electronics",
                                           "country": "US", "city": "", "currency": "USD",
                                           "timezone": "America/New_York", "phone": ""})
    assert response.status_code == 302
    assert db.session.get(Business, a_id).currency == "USD"
    assert b"$" in client.get("/inventory").data
    with tenant_scope(a_id):
        create_user(db.session, {"username": "kim", "full_name": "Kim", "password": "kim-pass-12",
                                 "role": "cashier"})
    cashier = pg_app.test_client()
    _login(cashier, "AAAA22", "kim", "kim-pass-12")
    assert cashier.post("/store", data={"store_name": "Hacked"}).status_code == 302
    db.session.expire_all()
    assert db.session.get(Business, a_id).name == "Alpha Traders"


def test_nightly_engine_run_covers_every_store(pg_app, two_stores):
    response = pg_app.test_client().get("/cron/engine", headers={"Authorization": "Bearer cron-test-secret"})
    assert response.get_json() == {"ok": True, "stores": 2, "products": 2}


def test_list_stores_command(pg_app, two_stores):
    result = pg_app.test_cli_runner().invoke(args=["list-stores"])
    assert result.exit_code == 0, result.output
    assert "AAAA22" in result.output and "BBBB33" in result.output
    assert "Row-level security: enforced" in result.output


def test_old_sessions_without_a_store_must_sign_in_again(pg_app, two_stores):
    client = pg_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {"id": 1, "username": "ali", "full_name": "Ali", "role": "owner"}
    assert client.get("/inventory").headers["Location"].endswith("/login")
