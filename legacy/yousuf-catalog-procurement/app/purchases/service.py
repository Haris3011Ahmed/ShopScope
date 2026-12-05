"""Recording a restock. One purchase is all-or-nothing, with ONE commit at the end."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.costing.engine import recalculate_average_cost
from app.models import Product, Purchase, User
from app.purchases.schemas import PurchaseCreate
from app.transactions.stock_manager import ProductNotFoundError, adjust_stock

MAX_QUANTITY = 1_000_000


class InvalidQuantityError(Exception):
    pass


class InactiveProductError(Exception):
    pass


async def record_purchase(
    db: AsyncSession, user: User, data: PurchaseCreate
) -> tuple[Purchase, Product]:
    # 1. Reject nonsense BEFORE touching the database.
    if not 1 <= data.quantity <= MAX_QUANTITY:
        raise InvalidQuantityError

    # 2. Fetch the product (404 if it does not exist, 400 if it was deactivated).
    product = await db.get(Product, data.product_id)
    if product is None:
        raise ProductNotFoundError(data.product_id)
    if not product.is_active:
        raise InactiveProductError

    # 3. Add the stock. adjust_stock LOCKS the row and holds the lock until we commit,
    #    so no sale can slip in between and make our average cost wrong.
    product = await adjust_stock(db, data.product_id, delta=data.quantity, reason="purchase")

    # 4. Work out the new average from the LOCKED values. The stock before this purchase
    #    is the stock now minus what we just added.
    stock_before = product.stock_quantity - data.quantity
    product.cost_price = recalculate_average_cost(
        stock_before, product.cost_price, data.quantity, data.unit_cost
    )

    # 5. Save the purchase record. Stock, average cost and record are saved together.
    purchase = Purchase(
        product_id=data.product_id,
        quantity=data.quantity,
        unit_cost=data.unit_cost,
        supplier=data.supplier,
        note=data.note,
        created_by=user.id,
    )
    db.add(purchase)
    await db.commit()  # the ONE commit

    # Reload so no attribute is left expired (async code cannot lazy-load later).
    await db.refresh(purchase)
    await db.refresh(product)
    return purchase, product


async def list_purchases(db: AsyncSession, product_id: int | None = None) -> list[Purchase]:
    query = select(Purchase)
    if product_id is not None:
        query = query.where(Purchase.product_id == product_id)
    result = await db.execute(query.order_by(Purchase.id.desc()))
    return list(result.scalars().all())
