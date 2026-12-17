import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Product, Sale
from app.services.sales_import_service import SalesImportError, import_sales, parse_sales_csv
from app.services.user_service import create_user
from app.tenancy import set_current_business
from tests.conftest import make_store
from tests.test_app import TestConfig

CSV = (b"receipt_key,sold_at,cashier_username,customer_name,payment_method,product_name,quantity\n"
       b"R1,2026-10-01T10:00:00+05:00,cash1,Ali,cash,Tea,2\n"
       b"R1,2026-10-01T10:00:00+05:00,cash1,Ali,cash,Milk,1\n"
       b"R2,2026-10-02T18:30:00,nobody,,card,tea,1\n")


@pytest.fixture
def app_ctx():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        set_current_business(make_store().id)
        owner = create_user(db.session, {"username": "boss", "full_name": "Boss", "password": "password123", "role": "owner"})
        create_user(db.session, {"username": "cash1", "full_name": "Cashier", "password": "password123", "role": "cashier"})
        cat = Category(name="Pantry")
        db.session.add(cat)
        db.session.flush()
        db.session.add_all([
            Product(name="Tea", category_id=cat.id, cost_price=80, sell_price=100, stock_quantity=5),
            Product(name="Milk", category_id=cat.id, cost_price=40, sell_price=50, stock_quantity=5),
        ])
        db.session.commit()
        yield app, owner
        set_current_business(None)


def test_import_creates_receipts_without_touching_stock(app_ctx):
    app, owner = app_ctx
    result = import_sales(db.session, parse_sales_csv(CSV), owner)
    assert result == {"receipts": 2, "lines": 3, "skipped": 0}
    sales = db.session.query(Sale).order_by(Sale.created_at).all()
    assert [s.total_amount for s in sales] == [250, 100]
    assert sales[0].cashier.username == "cash1"
    assert sales[1].cashier.username == "boss"  # unknown cashier falls back to the importer
    assert sales[0].items[0].unit_cost in (80, 40)
    assert {p.stock_quantity for p in db.session.query(Product)} == {5}


def test_reimporting_the_same_file_is_skipped(app_ctx):
    app, owner = app_ctx
    import_sales(db.session, parse_sales_csv(CSV), owner)
    again = import_sales(db.session, parse_sales_csv(CSV), owner)
    assert again == {"receipts": 0, "lines": 0, "skipped": 2}
    assert db.session.query(Sale).count() == 2


def test_unknown_products_are_rejected_before_writing(app_ctx):
    app, owner = app_ctx
    bad = CSV + b"R3,2026-10-03T09:00:00,cash1,,cash,Caviar,1\n"
    with pytest.raises(SalesImportError, match="Caviar"):
        import_sales(db.session, parse_sales_csv(bad), owner)
    assert db.session.query(Sale).count() == 0


@pytest.mark.parametrize("content,message", [
    (b"receipt_key,product_name,quantity\nR1,Tea,1\n", "sold_at"),
    (b"receipt_key,sold_at,product_name,quantity\nR1,yesterday,Tea,1\n", "ISO"),
    (b"receipt_key,sold_at,product_name,quantity\nR1,2026-10-01,Tea,0\n", "quantity"),
    (b"receipt_key,sold_at,product_name,quantity,payment_method\nR1,2026-10-01,Tea,1,cheque\n", "payment_method"),
])
def test_invalid_rows_are_reported(content, message):
    with pytest.raises(SalesImportError, match=message):
        parse_sales_csv(content)


def test_import_route_requires_owner_and_blocks_demo():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        make_store("DEMO22", "Demo Store")
    client = app.test_client()
    assert client.post("/import/sales").headers["Location"].endswith("/login")
    client.post("/demo-login")
    response = client.post("/import/sales")
    assert response.headers["Location"].endswith("/")
