"""Business flows against a real PostgreSQL database (row locks, NUMERIC money, time zones).

Run with TEST_DATABASE_URL pointing at an empty test database; skipped otherwise.
"""
import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Category, Expense, Product, ProductMetric, Return, ReturnItem, Sale, SaleItem, User
from app.services.analytics_service import store_analytics
from app.services.inventory_service import list_products
from app.services.purchase_service import record_purchase
from app.services.returns_service import ReturnValidationError, create_return
from app.services.sales_service import create_sale
from app.services.stock_age_service import run_costing
from app.services.stock_service import InsufficientStockError
from app.tenancy import set_current_business, tenant_scope
from tests.conftest import make_store


@pytest.fixture()
def shop(pg_app):
    store = make_store("SHOP01", "Corner Shop")
    set_current_business(store.id)
    owner = User(username="owner", full_name="Owner", hashed_password="x", role="owner")
    pantry, dairy = Category(name="Pantry"), Category(name="Dairy")
    db.session.add_all([owner, pantry, dairy])
    db.session.flush()
    tea = Product(name="Tea 100% Leaf", category_id=pantry.id, cost_price=80, sell_price=100,
                  stock_quantity=10, min_threshold=2)
    milk = Product(name="Milk", category_id=dairy.id, cost_price=150, sell_price=200,
                   stock_quantity=1, min_threshold=3)
    db.session.add_all([tea, milk])
    db.session.commit()
    return {"owner": owner, "tea": tea, "milk": milk, "pantry": pantry, "store": store}


def test_checkout_deducts_stock_and_snapshots_price_and_cost(shop):
    receipt = create_sale(db.session, shop["owner"], {
        "items": [{"product_id": shop["tea"].id, "quantity": 3}], "payment_method": "cash"})
    assert receipt["total_amount"] == 300
    db.session.refresh(shop["tea"])
    assert shop["tea"].stock_quantity == 7
    line = db.session.execute(select(SaleItem)).scalar_one()
    assert (line.unit_price, line.unit_cost, line.subtotal) == (100, 80, 300)


def test_checkout_without_enough_stock_changes_nothing(shop):
    with pytest.raises(InsufficientStockError):
        create_sale(db.session, shop["owner"], {"items": [
            {"product_id": shop["tea"].id, "quantity": 1},
            {"product_id": shop["milk"].id, "quantity": 2}], "payment_method": "cash"})
    db.session.expire_all()
    assert db.session.get(Product, shop["tea"].id).stock_quantity == 10
    assert db.session.execute(select(Sale)).first() is None


def test_two_cashiers_cannot_both_sell_the_last_unit(pg_app, shop):
    owner_id, milk_id, store_id = shop["owner"].id, shop["milk"].id, shop["store"].id
    barrier = threading.Barrier(2)
    outcomes = []

    def sell():
        with pg_app.app_context(), tenant_scope(store_id):
            cashier = db.session.get(User, owner_id)
            barrier.wait()
            try:
                create_sale(db.session, cashier, {"items": [{"product_id": milk_id, "quantity": 1}],
                                                  "payment_method": "card"})
                outcomes.append("sold")
            except InsufficientStockError:
                outcomes.append("refused")
            finally:
                db.session.remove()

    threads = [threading.Thread(target=sell) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert sorted(outcomes) == ["refused", "sold"]
    db.session.expire_all()
    assert db.session.get(Product, milk_id).stock_quantity == 0


def test_return_restores_stock_and_cannot_exceed_the_sale(shop):
    receipt = create_sale(db.session, shop["owner"], {
        "items": [{"product_id": shop["tea"].id, "quantity": 2}], "payment_method": "cash"})
    create_return(db.session, shop["owner"], {"sale_id": receipt["id"],
                                              "items": [{"product_id": shop["tea"].id, "quantity": 1}]})
    db.session.expire_all()
    assert db.session.get(Product, shop["tea"].id).stock_quantity == 9
    with pytest.raises(ReturnValidationError):
        create_return(db.session, shop["owner"], {"sale_id": receipt["id"],
                                                  "items": [{"product_id": shop["tea"].id, "quantity": 2}]})


def test_purchase_updates_weighted_average_cost_exactly(shop):
    _, product = record_purchase(db.session, shop["owner"], {
        "product_id": shop["tea"].id, "quantity": 3, "unit_cost": "90.10", "supplier": "Acme"})
    # (10 x 80 + 3 x 90.10) / 13 = 82.3307...
    db.session.expire_all()
    stored = db.session.get(Product, shop["tea"].id)
    assert stored.stock_quantity == 13
    assert stored.cost_price == pytest.approx(82.3308, abs=1e-9)


def test_analytics_nets_returns_values_stock_at_cost_and_uses_local_days(shop):
    now = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
    late_evening = datetime(2026, 12, 14, 20, 0, tzinfo=UTC)  # 01:00 on 15 Dec in Karachi
    sale = Sale(cashier_id=shop["owner"].id, total_amount=400, payment_method="cash", created_at=late_evening,
                items=[SaleItem(product_id=shop["tea"].id, quantity=4, unit_price=100, unit_cost=80, subtotal=400)])
    db.session.add(sale)
    db.session.flush()
    db.session.add(Return(sale_id=sale.id, processed_by=shop["owner"].id, created_at=late_evening + timedelta(hours=1),
                          items=[ReturnItem(product_id=shop["tea"].id, quantity=1)]))
    db.session.add(Expense(category="Rent", amount=50, date=now.date(), created_by=shop["owner"].id))
    db.session.commit()

    stats = store_analytics(db.session, "7", "Asia/Karachi", now=now)
    assert (stats["revenue"], stats["cogs"], stats["gross_profit"]) == (300, 240, 60)
    assert stats["net_profit"] == 10
    assert stats["margin"] == 20.0
    assert stats["inventory_value"] == 10 * 80 + 1 * 150   # at cost, not 10 x 100 + 1 x 200
    assert stats["low_stock_count"] == 1
    trend = dict(stats["trend"])
    assert trend["2026-12-15"] == 300 and trend["2026-12-14"] == 0
    assert stats["categories"][0] == {"name": "Pantry", "revenue": 300, "gross_profit": 60, "margin": 20.0, "units": 4}


def test_catalog_filters_run_in_sql(shop):
    assert [p.name for p in list_products(db.session, search="100%")] == ["Tea 100% Leaf"]
    assert [p.name for p in list_products(db.session, search="%")] == ["Tea 100% Leaf"]  # literal %, not a wildcard
    assert [p.name for p in list_products(db.session, search="_")] == []
    assert [p.name for p in list_products(db.session, low_stock_only=True)] == ["Milk"]
    assert [p.name for p in list_products(db.session, category_id=shop["pantry"].id)] == ["Tea 100% Leaf"]


def test_engine_costing_results_are_stored(shop):
    record_purchase(db.session, shop["owner"], {"product_id": shop["tea"].id, "quantity": 5, "unit_cost": 90})
    create_sale(db.session, shop["owner"], {"items": [{"product_id": shop["tea"].id, "quantity": 12}],
                                            "payment_method": "cash"})
    assert run_costing(db.session) == 2
    tea = db.session.get(ProductMetric, shop["tea"].id)
    # 10 opening at 80 and 5 at 90; FIFO sells all 10 old units and 2 new ones; 3 x 90 remain.
    assert (tea.opening_qty, tea.fifo_value, tea.fifo_cogs) == (10, 270, 980)


def test_cron_route_needs_the_secret(pg_app, shop):
    client = pg_app.test_client()
    assert client.get("/cron/engine").status_code == 404
    assert client.get("/cron/engine", headers={"Authorization": "Bearer wrong"}).status_code == 404
    response = client.get("/cron/engine", headers={"Authorization": "Bearer cron-test-secret"})
    assert response.status_code == 200 and response.get_json() == {"ok": True, "stores": 1, "products": 2}


def test_create_owner_command(pg_app):
    store = make_store("CLI001", "Cli Store")
    runner = pg_app.test_cli_runner()
    result = runner.invoke(args=["create-owner", "--store-code", "cli001", "--username", "boss",
                                 "--full-name", "Boss", "--password", "long-enough"])
    assert result.exit_code == 0, result.output
    set_current_business(store.id)
    assert db.session.execute(select(User.role).where(User.username == "boss")).scalar_one() == "owner"
    again = runner.invoke(args=["create-owner", "--store-code", "CLI001", "--username", "boss",
                                "--full-name", "B", "--password", "long-enough"])
    assert again.exit_code != 0 and "already taken" in again.output
    unknown = runner.invoke(args=["create-owner", "--store-code", "NOPE99", "--username", "x",
                                  "--full-name", "X", "--password", "long-enough"])
    assert unknown.exit_code != 0 and "no store has this code" in unknown.output


def test_recalculate_explains_a_missing_migration_instead_of_failing(pg_app, shop):
    from sqlalchemy import text
    owner_id, store_id = shop["owner"].id, shop["store"].id
    db.session.execute(text("DROP TABLE product_metrics"))
    db.session.commit()
    client = pg_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {"id": owner_id, "username": "owner", "full_name": "Owner", "role": "owner",
                           "business_id": store_id}
    response = client.post("/analytics/recalculate", data={"period": "30"}, follow_redirects=True)
    assert response.status_code == 200
    assert b"db upgrade" in response.data
    ProductMetric.__table__.create(db.engine)  # let the fixture drop it again
