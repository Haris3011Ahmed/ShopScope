"""Retail features: till discounts and tax, cash drawer shifts, purchase orders, stock counts,
suppliers and customers, product photos, analytics pages and exports.

Runs against PostgreSQL (TEST_DATABASE_URL) with row-level security switched on.
"""
import io
import json
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image
from sqlalchemy import select

from app.extensions import db
from app.models import (Category, Customer, Product, ProductImage, PurchaseOrder, Sale, SaleItem,
                        StockAdjustment, Supplier, User)
from app.services.analytics_service import product_analytics, store_analytics
from app.services.purchase_service import PurchaseOrderError, cancel_order, create_order, receive_order
from app.services.returns_service import create_return
from app.services.sales_service import SaleValidationError, create_sale, quote
from app.services.shift_service import ShiftError, add_cash_movement, close_shift, shift_report, start_shift
from app.services.stock_service import AdjustmentError, movement_history, record_adjustment
from app.tenancy import set_current_business, tenant_scope
from tests.conftest import make_store


@pytest.fixture()
def shop(pg_app):
    store = make_store("RTL001", "Retail Shop")
    set_current_business(store.id)
    owner = User(username="owner", full_name="Owner", hashed_password="x", role="owner")
    cashier = User(username="cash", full_name="Cashier", hashed_password="x", role="cashier")
    keeper = User(username="keep", full_name="Keeper", hashed_password="x", role="stock_keeper")
    pantry = Category(name="Pantry")
    db.session.add_all([owner, cashier, keeper, pantry])
    db.session.flush()
    tea = Product(name="Tea", sku="TEA-1", barcode="8901234567890", category_id=pantry.id, cost_price=80,
                  sell_price=100, stock_quantity=10, min_threshold=2, tax_rate=0)
    soap = Product(name="Soap", sku="SOAP-1", category_id=pantry.id, cost_price=30, sell_price=50,
                   stock_quantity=20, min_threshold=5, tax_rate=17)
    db.session.add_all([tea, soap])
    db.session.commit()
    for row in (store, owner, cashier, keeper, pantry, tea, soap):
        db.session.refresh(row)
    return {"store": store, "owner": owner, "cashier": cashier, "keeper": keeper, "tea": tea, "soap": soap,
            "pantry": pantry}


class _StoreClient:
    """Test client that puts the store back in scope after each request (requests clear it on teardown)."""

    def __init__(self, client, business_id):
        self._client, self._business_id = client, business_id

    def _call(self, method, *args, **kwargs):
        try:
            return getattr(self._client, method)(*args, **kwargs)
        finally:
            set_current_business(self._business_id)

    def get(self, *args, **kwargs):
        return self._call("get", *args, **kwargs)

    def post(self, *args, **kwargs):
        return self._call("post", *args, **kwargs)


def _client(app, shop, who="owner"):
    user, store = shop[who], shop["store"]
    data = {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role,
            "business_id": store.id, "store_code": store.code, "store_name": store.name,
            "must_change_password": False}
    client = app.test_client()
    with client.session_transaction() as session:
        session["user"] = data
    set_current_business(store.id)
    return _StoreClient(client, store.id)


# ------------------------------------------------------------------------- till

def test_quote_applies_line_and_cart_discounts_and_tax(shop):
    result = quote([{"product_id": 1, "quantity": 2, "unit_price": 100, "discount_percent": 10, "tax_rate": 0},
                    {"product_id": 2, "quantity": 1, "unit_price": 50, "discount_percent": 0, "tax_rate": 17}],
                   prices_include_tax=False, discount_kind="amount", discount_value=20, tendered=300)
    total = result["total"]
    # 200 gross tea less 10% = 180, plus 50 soap; the 20 off the cart is split 180:50.
    assert total["gross"] == 250 and total["discount"] == 40
    assert total["tax"] == pytest.approx(7.76, abs=0.01)   # 17% on soap's 50 - 4.35 share of the cart discount
    assert total["due"] == pytest.approx(217.76, abs=0.01)
    assert total["change"] == pytest.approx(82.24, abs=0.01)


def test_cash_short_is_refused_and_stock_is_untouched(shop):
    with pytest.raises(SaleValidationError, match="less than the amount due"):
        create_sale(db.session, shop["cashier"], {"items": [{"product_id": shop["tea"].id, "quantity": 2}],
                                                  "payment_method": "cash", "tendered": "150"})
    db.session.expire_all()
    assert db.session.get(Product, shop["tea"].id).stock_quantity == 10
    assert db.session.execute(select(Sale)).first() is None


def test_sale_with_discounts_customer_and_change_is_stored(shop):
    customer = Customer(name="Ayesha", phone="0300")
    db.session.add(customer)
    db.session.commit()
    receipt = create_sale(db.session, shop["cashier"], {
        "items": [{"product_id": shop["tea"].id, "quantity": 2, "discount_percent": 10}],
        "payment_method": "cash", "tendered": "500", "customer_id": customer.id,
        "discount_kind": "percent", "discount_value": "5"})
    sale = db.session.get(Sale, receipt["id"])
    assert float(sale.subtotal) == 200 and float(sale.total_amount) == 171   # 180 then 5% off
    assert float(sale.discount_amount) == 29 and float(sale.change_due) == 329
    assert sale.customer_id == customer.id and sale.customer_name == "Ayesha"
    assert float(sale.items[0].subtotal) == 171


def test_pos_checkout_over_http_redirects_to_receipt(pg_app, shop):
    client = _client(pg_app, shop, "cashier")
    response = client.post("/pos", data={"items_json": json.dumps([{"product_id": shop["soap"].id, "quantity": 3}]),
                                         "payment_method": "card"})
    assert response.status_code == 302 and "/sales/" in response.headers["Location"]
    page = client.get(response.headers["Location"])
    assert page.status_code == 200 and b"Retail Shop" in page.data
    quote_response = client.post("/api/pos/quote", json={"items": [{"product_id": shop["tea"].id, "quantity": 1}],
                                                           "payment_method": "cash", "tendered": 120})
    assert quote_response.status_code == 200 and quote_response.get_json()["total"]["change"] == 20


# ------------------------------------------------------------------- register

def test_shift_x_and_z_reports_count_cash(shop):
    shift = start_shift(db.session, shop["owner"], "1000")
    with pytest.raises(ShiftError):
        start_shift(db.session, shop["owner"], "0")
    create_sale(db.session, shop["cashier"], {"items": [{"product_id": shop["tea"].id, "quantity": 3}],
                                              "payment_method": "cash"})
    sale = create_sale(db.session, shop["cashier"], {"items": [{"product_id": shop["soap"].id, "quantity": 2}],
                                                     "payment_method": "card"})
    create_return(db.session, shop["cashier"], {"sale_id": sale["id"], "refund_method": "cash",
                                                "items": [{"product_id": shop["soap"].id, "quantity": 1}]})
    add_cash_movement(db.session, shop["owner"], shift, "out", "200", "Milk delivery")
    x = shift_report(db.session, shift, "Asia/Karachi")
    assert x["totals"]["receipts"] == 2 and x["totals"]["sales"] == 400
    # 1000 float + 300 cash sales - 50 cash refund - 200 paid out
    assert x["totals"]["expected_cash"] == 1050
    z = close_shift(db.session, shop["owner"], shift, "1040")
    assert z["totals"]["variance"] == -10
    assert shift.closed_at is not None and float(shift.expected_cash) == 1050


# ----------------------------------------------------------- purchase orders

def test_purchase_order_partial_then_full_receipt_updates_stock_and_cost(shop):
    supplier = Supplier(name="Tea Traders")
    db.session.add(supplier)
    db.session.commit()
    order = create_order(db.session, shop["owner"], supplier.id, [(shop["tea"].id, 10, 100)], place=True)
    line = order.items[0]
    assert receive_order(db.session, shop["owner"], order, {line.id: 4}) == 4
    assert order.status == "partial"
    with pytest.raises(PurchaseOrderError):
        receive_order(db.session, shop["owner"], order, {line.id: 7})
    with pytest.raises(PurchaseOrderError):
        cancel_order(db.session, order)
    receive_order(db.session, shop["owner"], order, {line.id: 6})
    db.session.refresh(shop["tea"])
    assert order.status == "received" and shop["tea"].stock_quantity == 20
    assert float(shop["tea"].cost_price) == 90   # (10 x 80 + 10 x 100) / 20, from the C++ wac module


# ------------------------------------------------------------- stock control

def test_adjustments_and_counts_are_recorded(shop):
    record_adjustment(db.session, shop["keeper"], shop["tea"].id, change=-2, reason="damaged")
    assert record_adjustment(db.session, shop["keeper"], shop["tea"].id, counted=8, reason="count") is None
    record_adjustment(db.session, shop["keeper"], shop["tea"].id, counted=11, reason="count")
    with pytest.raises(AdjustmentError):
        record_adjustment(db.session, shop["keeper"], shop["tea"].id, change=-50, reason="lost")
    with pytest.raises(AdjustmentError):
        record_adjustment(db.session, shop["keeper"], shop["tea"].id, change=1, reason="made-up")
    db.session.refresh(shop["tea"])
    assert shop["tea"].stock_quantity == 11
    changes = [a.quantity for a in db.session.execute(select(StockAdjustment).order_by(StockAdjustment.id)).scalars()]
    assert changes == [-2, 3]
    history = movement_history(db.session, shop["tea"].id)
    assert [h["change"] for h in history[:2]] == [3, -2]


def test_stock_count_page_saves_only_changed_rows(pg_app, shop):
    client = _client(pg_app, shop, "keeper")
    response = client.post("/stock/count", data={f"count_{shop['tea'].id}": "9", f"count_{shop['soap'].id}": "20"})
    assert response.status_code == 302
    db.session.expire_all()
    assert db.session.get(Product, shop["tea"].id).stock_quantity == 9
    assert db.session.execute(select(StockAdjustment)).scalars().all()[0].reason == "count"


# --------------------------------------------------------------------- photos

def _png(size=(900, 600)):
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 120, 40)).save(buffer, "PNG")
    return buffer.getvalue()


def test_product_photo_upload_is_resized_and_served(pg_app, shop):
    client = _client(pg_app, shop)
    response = client.post(f"/inventory/products/{shop['tea'].id}/edit", content_type="multipart/form-data", data={
        "name": "Tea", "category_id": str(shop["pantry"].id), "sell_price": "100", "cost_price": "80",
        "min_threshold": "2", "unit": "pcs", "tax_rate": "0", "sku": "TEA-1", "barcode": "8901234567890",
        "image": (io.BytesIO(_png()), "tea.png")})
    assert response.status_code == 302, response.data[:400]
    db.session.expire_all()
    product = db.session.get(Product, shop["tea"].id)
    assert product.image_path
    stored = db.session.execute(select(ProductImage)).scalar_one()
    assert max(Image.open(io.BytesIO(stored.data)).size) <= 640
    image = client.get(f"/inventory/products/{product.id}/image?v={product.image_path}")
    assert image.status_code == 200 and image.mimetype == "image/webp"


def test_non_image_upload_is_rejected(pg_app, shop):
    client = _client(pg_app, shop)
    response = client.post(f"/inventory/products/{shop['tea'].id}/edit", content_type="multipart/form-data", data={
        "name": "Tea", "category_id": str(shop["pantry"].id), "sell_price": "100", "cost_price": "80",
        "min_threshold": "2", "unit": "pcs", "tax_rate": "0", "image": (io.BytesIO(b"not an image"), "x.png")})
    assert response.status_code in (200, 400)
    assert db.session.execute(select(ProductImage)).first() is None


# ------------------------------------------------------------------ analytics

def test_store_and_product_analytics(shop):
    now = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
    for days_ago, qty in [(1, 2), (2, 1), (8, 3)]:
        at = now - timedelta(days=days_ago)
        db.session.add(Sale(cashier_id=shop["cashier"].id, total_amount=qty * 100, subtotal=qty * 100,
                            payment_method="mobile", created_at=at,
                            items=[SaleItem(product_id=shop["tea"].id, quantity=qty, unit_price=100, unit_cost=80,
                                            subtotal=qty * 100)]))
    db.session.commit()
    stats = store_analytics(db.session, "7", "Asia/Karachi", now=now)
    assert stats["revenue"] == 300 and stats["receipts"] == 2
    assert stats["payments"][0]["method"] == "Mobile wallet"
    assert stats["changes"]["revenue"] == 0.0   # 300 in the previous 7 days too
    assert sum(cell["revenue"] for cell in stats["heat"]) == 300
    tea = next(p for p in stats["products"] if p["id"] == shop["tea"].id)
    assert tea["abc"] == "A" and tea["units"] == 3

    detail = product_analytics(db.session, shop["tea"], "Asia/Karachi", days=30, now=now)
    assert detail["totals"]["units"] == 6 and len(detail["history"]) == 30
    assert detail["history"][-1]["stock"] == 10
    assert len(detail["forecast"]) == 30
    # Three sale days in the 90-day window: an occasional seller, so Croston's method keeps a
    # sensible rate instead of smoothing it towards zero over the quiet days.
    assert detail["method"].startswith("Sells now and then")
    assert 0.05 < detail["stats"]["daily_demand"] < 1


def test_analytics_export_and_pages_render(pg_app, shop):
    client = _client(pg_app, shop)
    page = client.get("/analytics?period=90")
    assert page.status_code == 200 and b"Busiest times" in page.data
    csv = client.get("/analytics/products.csv?period=30")
    assert csv.status_code == 200 and csv.mimetype == "text/csv" and b"Tea" in csv.data


@pytest.mark.parametrize("who, pages", [
    ("owner", ["/", "/pos", "/returns", "/sales", "/customers", "/register", "/inventory", "/inventory/products/new",
               "/stock", "/stock/count", "/purchases", "/purchases/orders/new", "/suppliers", "/analytics",
               "/expenses", "/staff", "/store", "/import"]),
    ("cashier", ["/pos", "/returns", "/sales", "/customers", "/register"]),
    ("keeper", ["/inventory", "/stock", "/stock/count", "/purchases", "/suppliers"]),
])
def test_every_page_renders_for_its_roles(pg_app, shop, who, pages):
    client = _client(pg_app, shop, who)
    for path in pages:
        response = client.get(path, follow_redirects=True)
        assert response.status_code == 200, path
        assert b"Traceback" not in response.data


def test_detail_pages_render(pg_app, shop):
    supplier = Supplier(name="Tea Traders")
    customer = Customer(name="Bilal")
    db.session.add_all([supplier, customer])
    db.session.commit()
    order = create_order(db.session, shop["owner"], supplier.id, [(shop["tea"].id, 5, 80)])
    sale = create_sale(db.session, shop["cashier"], {"items": [{"product_id": shop["tea"].id, "quantity": 1}],
                                                     "payment_method": "cash", "customer_id": customer.id})
    shift = start_shift(db.session, shop["owner"], "500")
    client = _client(pg_app, shop)
    for path in [f"/inventory/products/{shop['tea'].id}", f"/inventory/products/{shop['tea'].id}?days=365",
                 f"/suppliers/{supplier.id}", f"/customers/{customer.id}", f"/purchases/orders/{order.id}",
                 f"/sales/{sale['id']}", f"/register/shifts/{shift.id}", f"/returns?sale_id={sale['id']}",
                 "/sales?format=csv"]:
        response = client.get(path)
        assert response.status_code == 200, path


def test_cashier_cannot_open_owner_pages(pg_app, shop):
    client = _client(pg_app, shop, "cashier")
    for path in ["/analytics", "/analytics/products.csv", "/purchases", "/stock", "/store"]:
        assert client.get(path).status_code == 302, path


# ------------------------------------------------------------------ isolation

def test_new_tables_are_isolated_between_stores(pg_app, shop):
    db.session.add_all([Supplier(name="Only in shop one"), Customer(name="Shop one regular")])
    db.session.commit()
    other = make_store("RTL002", "Other Shop")
    with tenant_scope(other.id):
        assert db.session.execute(select(Supplier)).first() is None
        assert db.session.execute(select(Customer)).first() is None
        assert db.session.execute(select(Product)).first() is None
        assert db.session.execute(select(PurchaseOrder)).first() is None


def test_catalog_replace_clears_orders_adjustments_and_photos(pg_app, shop):
    supplier = Supplier(name="Tea Traders")
    db.session.add(supplier)
    db.session.commit()
    create_order(db.session, shop["owner"], supplier.id, [(shop["tea"].id, 5, 80)])
    record_adjustment(db.session, shop["owner"], shop["tea"].id, change=-1, reason="damaged")
    db.session.add(ProductImage(product_id=shop["soap"].id, data=b"x", content_type="image/webp"))
    db.session.commit()
    client = _client(pg_app, shop)
    csv = b"name,category,cost_price,sell_price,stock_quantity,min_threshold\nRice,Staples,100,120,5,1\n"
    response = client.post("/import", content_type="multipart/form-data",
                           data={"confirm_replace": "yes", "file": (io.BytesIO(csv), "catalog.csv")})
    assert response.status_code == 200
    db.session.expire_all()
    assert [p.name for p in db.session.execute(select(Product)).scalars()] == ["Rice"]
    assert db.session.execute(select(PurchaseOrder)).first() is None
    assert db.session.execute(select(Supplier)).scalar_one().name == "Tea Traders"   # suppliers are kept
