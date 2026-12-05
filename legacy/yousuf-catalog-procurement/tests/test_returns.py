"""Customer returns."""

from sqlalchemy import select

from app.models import Product
from tests.factories import auth_header, create_category, create_product, create_user

SALES = "/api/sales"
RETURNS = "/api/returns"


async def login_as(db, role: str):
    user = await create_user(db, username=f"{role}-user", role=role)
    return auth_header(user)


async def stock_of(db, product_id: int) -> int:
    result = await db.execute(
        select(Product.stock_quantity)
        .where(Product.id == product_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def make_sale(client, headers, product_id: int, quantity: int) -> int:
    body = {"items": [{"product_id": product_id, "quantity": quantity}], "payment_method": "cash"}
    response = await client.post(SALES, json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_valid_return_increases_stock(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=10)
    headers = await login_as(db, "cashier")
    sale_id = await make_sale(client, headers, p.id, 4)
    assert await stock_of(db, p.id) == 6
    body = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 3}], "reason": "damaged"}
    response = await client.post(RETURNS, json=body, headers=headers)
    assert response.status_code == 201, response.text
    out = response.json()
    assert out["sale_id"] == sale_id
    assert out["reason"] == "damaged"
    assert out["items"] == [{"product_id": p.id, "quantity": 3}]
    assert await stock_of(db, p.id) == 9


async def test_returning_more_than_sold_is_400_and_changes_nothing(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=10)
    headers = await login_as(db, "cashier")
    sale_id = await make_sale(client, headers, p.id, 2)
    await db.commit()
    body = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 5}]}
    response = await client.post(RETURNS, json=body, headers=headers)
    assert response.status_code == 400
    assert response.json() == {"detail": "Return quantity exceeds original sale"}
    assert await stock_of(db, p.id) == 8


async def test_two_partial_returns_cannot_exceed_what_was_sold(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=10)
    headers = await login_as(db, "cashier")
    sale_id = await make_sale(client, headers, p.id, 3)
    first = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 2}]}
    assert (await client.post(RETURNS, json=first, headers=headers)).status_code == 201
    second = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 2}]}
    assert (await client.post(RETURNS, json=second, headers=headers)).status_code == 400
    last = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 1}]}
    assert (await client.post(RETURNS, json=last, headers=headers)).status_code == 201
    assert await stock_of(db, p.id) == 10


async def test_returning_a_product_not_in_the_sale_is_400(client, db):
    cat = await create_category(db)
    sold = await create_product(db, cat.id, name="Sold", stock_quantity=10)
    other = await create_product(db, cat.id, name="Other", stock_quantity=10)
    headers = await login_as(db, "cashier")
    sale_id = await make_sale(client, headers, sold.id, 1)
    body = {"sale_id": sale_id, "items": [{"product_id": other.id, "quantity": 1}]}
    assert (await client.post(RETURNS, json=body, headers=headers)).status_code == 400


async def test_unknown_sale_is_404(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id)
    headers = await login_as(db, "cashier")
    body = {"sale_id": 999999, "items": [{"product_id": p.id, "quantity": 1}]}
    assert (await client.post(RETURNS, json=body, headers=headers)).status_code == 404


async def test_stock_keeper_cannot_return(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=10)
    cashier_headers = await login_as(db, "cashier")
    sale_id = await make_sale(client, cashier_headers, p.id, 1)
    keeper = await login_as(db, "stock_keeper")
    body = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 1}]}
    assert (await client.post(RETURNS, json=body, headers=keeper)).status_code == 403
    assert (await client.get(RETURNS, headers=keeper)).status_code == 403


async def test_owner_can_return_and_history_lists_it(client, db):
    cat = await create_category(db)
    p = await create_product(db, cat.id, stock_quantity=10)
    headers = await login_as(db, "owner")
    sale_id = await make_sale(client, headers, p.id, 2)
    body = {"sale_id": sale_id, "items": [{"product_id": p.id, "quantity": 1}]}
    assert (await client.post(RETURNS, json=body, headers=headers)).status_code == 201
    history = (await client.get(RETURNS, headers=headers)).json()
    assert len(history) == 1 and history[0]["sale_id"] == sale_id


async def test_zero_quantity_is_422(client, db):
    headers = await login_as(db, "cashier")
    body = {"sale_id": 1, "items": [{"product_id": 1, "quantity": 0}]}
    assert (await client.post(RETURNS, json=body, headers=headers)).status_code == 422
