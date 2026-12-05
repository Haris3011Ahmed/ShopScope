"""Checks that the tables exist and that the database refuses bad data."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Category, Product, Sale, SaleItem, User


async def make_user(db, username="ali", role="owner"):
    user = User(username=username, full_name="Ali", hashed_password="x", role=role)
    db.add(user)
    await db.flush()
    return user


async def make_product(db, **overrides):
    category = Category(name=overrides.pop("category_name", "Tea"))
    db.add(category)
    await db.flush()
    values = {"name": "Tapal 190g", "category_id": category.id, "sell_price": 355.0}
    values.update(overrides)
    product = Product(**values)
    db.add(product)
    await db.flush()
    return product


async def test_user_and_product_roundtrip(db):
    user = await make_user(db)
    product = await make_product(db, cost_price=320.0, stock_quantity=48, min_threshold=10)
    found = (await db.execute(select(Product).where(Product.id == product.id))).scalar_one()
    assert found.name == "Tapal 190g"
    assert found.stock_quantity == 48
    assert found.is_active is True
    assert found.category.name == "Tea"
    assert user.is_active is True
    assert user.created_at is not None


async def test_duplicate_username_is_rejected(db):
    await make_user(db, username="ali")
    with pytest.raises(IntegrityError):
        await make_user(db, username="ali")
    await db.rollback()


async def test_invalid_role_is_rejected(db):
    with pytest.raises(IntegrityError):
        await make_user(db, role="boss")
    await db.rollback()


async def test_negative_stock_is_rejected_by_the_database(db):
    with pytest.raises(IntegrityError):
        await make_product(db, stock_quantity=-1)
    await db.rollback()


async def test_sale_with_items_loads_together(db):
    cashier = await make_user(db, role="cashier")
    product = await make_product(db)
    sale = Sale(cashier_id=cashier.id, total_amount=710.0, payment_method="cash")
    db.add(sale)
    await db.flush()
    db.add(
        SaleItem(
            sale_id=sale.id, product_id=product.id, quantity=2, unit_price=355.0, subtotal=710.0
        )
    )
    await db.flush()
    sale_id = sale.id  # save the id BEFORE expire_all(), which marks objects as stale
    db.expire_all()
    loaded = (await db.execute(select(Sale).where(Sale.id == sale_id))).scalar_one()
    assert len(loaded.items) == 1
    assert loaded.items[0].product.name == "Tapal 190g"
    assert loaded.cashier.username == "ali"
