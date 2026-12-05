"""Tests for /api/purchases (restocking and average cost)."""

import pytest
from sqlalchemy import func, select

from app.models import Purchase, SaleItem
from tests.factories import auth_header, create_category, create_product, create_user

PURCHASES = "/api/purchases"
SALES = "/api/sales"

PRODUCT_KEYS = {
    "id",
    "name",
    "category_id",
    "image_path",
    "cost_price",
    "sell_price",
    "stock_quantity",
    "min_threshold",
    "is_active",
}


async def login_as(db, role: str):
    user = await create_user(db, username=f"{role}-user", role=role)
    return auth_header(user)


def purchase_body(product_id: int, **changes) -> dict:
    body = {
        "product_id": product_id,
        "quantity": 100,
        "unit_cost": 50.0,
        "supplier": "Ali Traders",
        "note": "first delivery",
    }
    body.update(changes)
    return body


async def count_purchases(db) -> int:
    return (await db.execute(select(func.count()).select_from(Purchase))).scalar_one()


# ---------- the costing rules ----------


async def test_first_purchase_sets_cost_to_unit_cost_exactly(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=0, cost_price=0.0)
    headers = await login_as(db, "stock_keeper")
    response = await client.post(PURCHASES, json=purchase_body(product.id), headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["product"]["cost_price"] == 50.0
    assert body["product"]["stock_quantity"] == 100
    assert set(body["product"]) == PRODUCT_KEYS


async def test_second_purchase_gives_the_weighted_average(client, db):
    # By hand: (100 * 50 + 50 * 60) / 150 = 8000 / 150 = 53.333...
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=100, cost_price=50.0)
    headers = await login_as(db, "stock_keeper")
    response = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=50, unit_cost=60.0), headers=headers
    )
    assert response.status_code == 201
    assert response.json()["product"]["cost_price"] == pytest.approx(53.33, abs=0.01)
    assert response.json()["product"]["stock_quantity"] == 150


async def test_ten_at_100_plus_ten_at_120_is_110(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=10, cost_price=100.0)
    headers = await login_as(db, "owner")
    response = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=10, unit_cost=120.0), headers=headers
    )
    assert response.json()["product"]["cost_price"] == pytest.approx(110.0)


async def test_stock_increases_by_exactly_the_purchased_quantity(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=7)
    headers = await login_as(db, "owner")
    await client.post(PURCHASES, json=purchase_body(product.id, quantity=5), headers=headers)
    await db.refresh(product)
    assert product.stock_quantity == 12


async def test_cost_snapshot_on_a_sale_and_the_next_average(client, db):
    category = await create_category(db)
    product = await create_product(
        db, category.id, stock_quantity=10, cost_price=100.0, sell_price=200.0
    )
    keeper = await login_as(db, "stock_keeper")
    cashier = await login_as(db, "cashier")

    first = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=10, unit_cost=120.0), headers=keeper
    )
    assert first.json()["product"]["cost_price"] == pytest.approx(110.0)

    sale = await client.post(
        SALES,
        json={"items": [{"product_id": product.id, "quantity": 5}], "payment_method": "cash"},
        headers=cashier,
    )
    assert sale.status_code == 201
    costs = (
        await db.execute(select(SaleItem.unit_cost).where(SaleItem.product_id == product.id))
    ).scalars().all()
    assert costs == [pytest.approx(110.0)]  # the sale kept the cost AT THAT MOMENT

    # 15 units left at 110. Buying 15 more at 130: (15 * 110 + 15 * 130) / 30 = 120.
    second = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=15, unit_cost=130.0), headers=keeper
    )
    assert second.json()["product"]["cost_price"] == pytest.approx(120.0)
    assert second.json()["product"]["stock_quantity"] == 30
    assert costs == [pytest.approx(110.0)]  # the old sale line is untouched


# ---------- the saved record ----------


async def test_purchase_record_keeps_supplier_note_and_who_made_it(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    keeper = await create_user(db, username="keeper", role="stock_keeper")
    response = await client.post(
        PURCHASES, json=purchase_body(product.id), headers=auth_header(keeper)
    )
    purchase = response.json()["purchase"]
    assert purchase["product_id"] == product.id
    assert purchase["quantity"] == 100
    assert purchase["unit_cost"] == 50.0
    assert purchase["supplier"] == "Ali Traders"
    assert purchase["note"] == "first delivery"
    assert purchase["created_by"] == keeper.id
    assert purchase["created_at"]
    assert await count_purchases(db) == 1


# ---------- rejected requests ----------


@pytest.mark.parametrize("quantity", [0, -5])
async def test_zero_or_negative_quantity_is_400_and_changes_nothing(client, db, quantity):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=10)
    headers = await login_as(db, "owner")
    response = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=quantity), headers=headers
    )
    assert response.status_code == 400
    await db.refresh(product)
    assert product.stock_quantity == 10
    assert await count_purchases(db) == 0


async def test_absurdly_large_quantity_is_400(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    response = await client.post(
        PURCHASES, json=purchase_body(product.id, quantity=5_000_000), headers=headers
    )
    assert response.status_code == 400


async def test_unknown_product_is_404(client, db):
    headers = await login_as(db, "owner")
    response = await client.post(PURCHASES, json=purchase_body(99999), headers=headers)
    assert response.status_code == 404


async def test_inactive_product_cannot_be_restocked(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id, stock_quantity=3, is_active=False)
    headers = await login_as(db, "owner")
    response = await client.post(PURCHASES, json=purchase_body(product.id), headers=headers)
    assert response.status_code == 400
    await db.refresh(product)
    assert product.stock_quantity == 3


@pytest.mark.parametrize(
    "changes",
    [
        {"unit_cost": -1.0},
        {"quantity": "abc"},
        {"product_id": None},
        {"unit_cost": None},
    ],
)
async def test_invalid_bodies_are_422(client, db, changes):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    body = purchase_body(product.id)
    body.update(changes)  # changes may replace product_id itself
    response = await client.post(PURCHASES, json=body, headers=headers)
    assert response.status_code == 422


# ---------- who is allowed ----------


@pytest.mark.parametrize("role", ["owner", "stock_keeper"])
async def test_owner_and_stock_keeper_can_record_purchases(client, db, role):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, role)
    response = await client.post(PURCHASES, json=purchase_body(product.id), headers=headers)
    assert response.status_code == 201


async def test_cashier_cannot_record_or_view_purchases(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "cashier")
    post = await client.post(PURCHASES, json=purchase_body(product.id), headers=headers)
    get = await client.get(PURCHASES, headers=headers)
    assert post.status_code == 403
    assert get.status_code == 403


async def test_requests_without_a_token_are_401(client):
    assert (await client.get(PURCHASES)).status_code == 401
    assert (await client.post(PURCHASES, json=purchase_body(1))).status_code == 401


# ---------- history ----------


async def test_history_lists_newest_first(client, db):
    category = await create_category(db)
    product = await create_product(db, category.id)
    headers = await login_as(db, "owner")
    await client.post(PURCHASES, json=purchase_body(product.id, quantity=1), headers=headers)
    await client.post(PURCHASES, json=purchase_body(product.id, quantity=2), headers=headers)
    response = await client.get(PURCHASES, headers=headers)
    assert response.status_code == 200
    assert [p["quantity"] for p in response.json()] == [2, 1]


async def test_history_can_be_filtered_by_product(client, db):
    category = await create_category(db)
    tea = await create_product(db, category.id, name="Tea")
    oil = await create_product(db, category.id, name="Oil")
    headers = await login_as(db, "owner")
    await client.post(PURCHASES, json=purchase_body(tea.id), headers=headers)
    await client.post(PURCHASES, json=purchase_body(oil.id), headers=headers)
    response = await client.get(f"{PURCHASES}?product_id={oil.id}", headers=headers)
    assert [p["product_id"] for p in response.json()] == [oil.id]
