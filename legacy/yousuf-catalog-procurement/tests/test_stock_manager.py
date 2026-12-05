"""adjust_stock: the one function allowed to change stock. Includes the concurrency test."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product
from app.transactions.stock_manager import (
    InsufficientStockError,
    ProductNotFoundError,
    adjust_stock,
)
from tests.factories import create_category, create_product


async def fresh_stock(db, product_id: int) -> int:
    result = await db.execute(
        select(Product.stock_quantity)
        .where(Product.id == product_id)
        .execution_options(populate_existing=True)
    )
    return result.scalar_one()


async def test_positive_delta_adds_exactly_that_amount(db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=10)
    updated = await adjust_stock(db, product.id, delta=7, reason="purchase")
    assert updated.stock_quantity == 17
    assert await fresh_stock(db, product.id) == 17


async def test_negative_delta_within_stock_subtracts(db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=10)
    updated = await adjust_stock(db, product.id, delta=-4, reason="sale")
    assert updated.stock_quantity == 6
    assert await fresh_stock(db, product.id) == 6


async def test_selling_exactly_all_stock_is_allowed(db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=3)
    updated = await adjust_stock(db, product.id, delta=-3, reason="sale")
    assert updated.stock_quantity == 0


async def test_negative_delta_larger_than_stock_raises_and_changes_nothing(db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=2)
    with pytest.raises(InsufficientStockError) as info:
        await adjust_stock(db, product.id, delta=-5, reason="sale")
    assert info.value.product_id == product.id
    assert info.value.requested == 5
    assert info.value.available == 2
    assert await fresh_stock(db, product.id) == 2


async def test_unknown_product_raises(db):
    with pytest.raises(ProductNotFoundError):
        await adjust_stock(db, 999999, delta=1, reason="purchase")


async def test_unknown_reason_is_rejected(db):
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=2)
    with pytest.raises(ValueError):
        await adjust_stock(db, product.id, delta=1, reason="because")
    assert await fresh_stock(db, product.id) == 2


async def test_adjust_stock_does_not_commit(db):
    """Yousaf's rule: the caller commits once at the end, so a rollback undoes everything."""
    cat = await create_category(db)
    product = await create_product(db, cat.id, stock_quantity=10)
    await db.commit()  # save the test data itself
    product_id = product.id  # copy the id now: rollback() expires the product object
    await adjust_stock(db, product_id, delta=-4, reason="sale")
    await db.rollback()
    assert await fresh_stock(db, product_id) == 10


async def test_two_cashiers_cannot_both_sell_the_last_unit(engine):
    """THE important test: two real sessions, one unit of stock, both try to sell it."""
    tag = uuid4().hex[:8]
    async with AsyncSession(engine, expire_on_commit=False) as setup:
        cat = Category(name=f"concurrency-{tag}")
        setup.add(cat)
        await setup.flush()
        product = Product(name=f"Last unit {tag}", category_id=cat.id, sell_price=10.0,
                          cost_price=5.0, stock_quantity=1, min_threshold=0)
        setup.add(product)
        await setup.commit()
        product_id, category_id = product.id, cat.id

    async def cashier() -> str:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            try:
                await adjust_stock(session, product_id, delta=-1, reason="sale")
                # Hold the lock for a moment so the two checkouts really overlap.
                await asyncio.sleep(0.3)
                await session.commit()
                return "sold"
            except InsufficientStockError:
                await session.rollback()
                return "refused"

    try:
        results = await asyncio.gather(cashier(), cashier())
        assert sorted(results) == ["refused", "sold"], results
        async with AsyncSession(engine) as check:
            assert await fresh_stock(check, product_id) == 0
    finally:
        async with AsyncSession(engine) as cleanup:
            await cleanup.execute(delete(Product).where(Product.id == product_id))
            await cleanup.execute(delete(Category).where(Category.id == category_id))
            await cleanup.commit()
