"""POS checkout: atomic, role-protected, prices snapshotted."""

from sqlalchemy import select

from app.models import Product, SaleItem
from tests.factories import auth_header, create_category, create_product, create_user

SALES = "/api/sales"


async def login_as(db, role: str):
    user = await create_user(db, username=f"{role}-user", role=role, full_name=f"{role} person")
    return user, auth_header(user)


async def login_as_owner(db):
    user = await create_user(db, username="the-owner", role="owner")
    return auth_header(user)


async def stock_of(db, product_id: int) -> int:
    result = await db.execute(
        select(Product.stock_quantity)
        .where(Product.id == product_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def test_checkout_in_stock_returns_receipt_with_correct_total(client, db):
    cat = await create_category(db)
    a = await create_product(
        db, cat.id, name="A", sell_price=100.0, cost_price=60.0, stock_quantity=10
    )
    b = await create_product(
        db, cat.id, name="B", sell_price=25.5, cost_price=10.0, stock_quantity=10
    )
    _, headers = await login_as(db, "cashier")
    body = {
        "items": [{"product_id": a.id, "quantity": 2}, {"product_id": b.id, "quantity": 3}],
        "payment_method": "cash",
        "customer_name": "Sara",
    }
    response = await client.post(SALES, json=body, headers=headers)
    assert response.status_code == 201, response.text
    receipt = response.json()
    expected_total = 2 * 100.0 + 3 * 25.5  # 276.5, worked out by hand
    assert receipt["total_amount"] == expected_total
    assert receipt["cashier_name"] == "cashier person"
    assert receipt["payment_method"] == "cash"
    assert receipt["customer_name"] == "Sara"
    assert {i["product_name"]: (i["quantity"], i["unit_price"], i["subtotal"])
            for i in receipt["items"]} == {"A": (2, 100.0, 200.0), "B": (3, 25.5, 76.5)}
    assert await stock_of(db, a.id) == 8
    assert await stock_of(db, b.id) == 7


async def test_sale_line_saves_unit_cost_from_product_cost_price(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, sell_price=100.0, cost_price=62.5, stock_quantity=5)
    _, headers = await login_as(db, "cashier")
    body = {"items": [{"product_id": p.id, "quantity": 2}], "payment_method": "cash"}
    response = await client.post(SALES, json=body, headers=headers)
    assert response.status_code == 201
    line = (await db.execute(select(SaleItem).where(SaleItem.product_id == p.id))).scalar_one()
    assert line.unit_cost == 62.5
    assert line.unit_price == 100.0


async def test_one_item_out_of_stock_rejects_whole_sale_and_changes_no_stock(client, db):
    cat = await create_category(db)
    a = await create_product(db, cat.id, name="A", stock_quantity=10)
    b = await create_product(db, cat.id, name="B", stock_quantity=10)
    c = await create_product(db, cat.id, name="C", stock_quantity=1)  # highest id: fails last
    _, headers = await login_as(db, "cashier")
    await db.commit()  # save the test data, so the failed sale can only undo ITS OWN work
    a_id, b_id, c_id = a.id, b.id, c.id  # copy ids now: the failed sale's rollback expires a, b, c
    body = {
        "items": [
            {"product_id": a_id, "quantity": 2},
            {"product_id": b_id, "quantity": 2},
            {"product_id": c_id, "quantity": 5},
        ],
        "payment_method": "cash",
    }
    response = await client.post(SALES, json=body, headers=headers)
    assert response.status_code == 400
    assert response.json() == {"detail": "Not enough stock for C"}
    assert await stock_of(db, a_id) == 10
    assert await stock_of(db, b_id) == 10
    assert await stock_of(db, c_id) == 1
    assert (await client.get(SALES, headers=(await login_as_owner(db)))).json() == []


async def test_stock_keeper_cannot_checkout(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id)
    _, headers = await login_as(db, "stock_keeper")
    body = {"items": [{"product_id": p.id, "quantity": 1}], "payment_method": "cash"}
    assert (await client.post(SALES, json=body, headers=headers)).status_code == 403


async def test_owner_can_checkout(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id)
    _, headers = await login_as(db, "owner")
    body = {"items": [{"product_id": p.id, "quantity": 1}], "payment_method": "card"}
    assert (await client.post(SALES, json=body, headers=headers)).status_code == 201


async def test_receipt_keeps_old_price_after_product_price_changes(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, sell_price=100.0, stock_quantity=5)
    _, headers = await login_as(db, "cashier")
    body = {"items": [{"product_id": p.id, "quantity": 1}], "payment_method": "cash"}
    sale_id = (await client.post(SALES, json=body, headers=headers)).json()["id"]
    p.sell_price = 999.0
    await db.commit()
    receipt = (await client.get(f"{SALES}/{sale_id}", headers=headers)).json()
    assert receipt["items"][0]["unit_price"] == 100.0
    assert receipt["total_amount"] == 100.0


async def test_same_product_twice_in_cart_is_merged(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, sell_price=10.0, stock_quantity=5)
    _, headers = await login_as(db, "cashier")
    body = {
        "items": [{"product_id": p.id, "quantity": 2}, {"product_id": p.id, "quantity": 1}],
        "payment_method": "cash",
    }
    receipt = (await client.post(SALES, json=body, headers=headers)).json()
    assert len(receipt["items"]) == 1
    assert receipt["items"][0]["quantity"] == 3
    assert await stock_of(db, p.id) == 2


async def test_inactive_and_unknown_products_are_rejected(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, is_active=False)
    _, headers = await login_as(db, "cashier")
    await db.commit()
    body = {"items": [{"product_id": p.id, "quantity": 1}], "payment_method": "cash"}
    assert (await client.post(SALES, json=body, headers=headers)).status_code == 400
    body = {"items": [{"product_id": 999999, "quantity": 1}], "payment_method": "cash"}
    assert (await client.post(SALES, json=body, headers=headers)).status_code == 404


async def test_invalid_bodies_are_422(client, db):
    _, headers = await login_as(db, "cashier")
    for body in (
        {"items": [], "payment_method": "cash"},
        {"items": [{"product_id": 1, "quantity": 0}], "payment_method": "cash"},
        {"items": [{"product_id": 1, "quantity": 1}]},
    ):
        assert (await client.post(SALES, json=body, headers=headers)).status_code == 422


async def test_list_sales_is_owner_only_and_date_filtered(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=5)
    cashier, cheaders = await login_as(db, "cashier")
    body = {"items": [{"product_id": p.id, "quantity": 1}], "payment_method": "cash"}
    await client.post(SALES, json=body, headers=cheaders)
    assert (await client.get(SALES, headers=cheaders)).status_code == 403
    oheaders = await login_as_owner(db)
    assert len((await client.get(SALES, headers=oheaders)).json()) == 1
    far_past = await client.get(SALES, params={"date_to": "2000-01-01"}, headers=oheaders)
    assert far_past.json() == []
    far_future = await client.get(SALES, params={"date_from": "2999-01-01"}, headers=oheaders)
    assert far_future.json() == []
    wide = await client.get(
        SALES, params={"date_from": "2000-01-01", "date_to": "2999-01-01"}, headers=oheaders
    )
    assert len(wide.json()) == 1


async def test_get_unknown_sale_is_404(client, db):
    _, headers = await login_as(db, "cashier")
    assert (await client.get(f"{SALES}/999999", headers=headers)).status_code == 404
