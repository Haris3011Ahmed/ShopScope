"""POS checkout. One sale is all-or-nothing: if any item fails, nothing is saved."""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Product, Sale, SaleItem, User
from app.sales.schemas import ReceiptItem, SaleCreate, SaleReceipt
from app.transactions.stock_manager import (
    InsufficientStockError,
    ProductNotFoundError,
    adjust_stock,
)


def to_receipt(sale: Sale) -> SaleReceipt:
    return SaleReceipt(
        id=sale.id,
        cashier_name=sale.cashier.full_name,
        items=[
            ReceiptItem(
                product_name=item.product.name,
                quantity=item.quantity,
                unit_price=item.unit_price,
                subtotal=item.subtotal,
            )
            for item in sorted(sale.items, key=lambda i: i.id)
        ],
        total_amount=sale.total_amount,
        payment_method=sale.payment_method,
        customer_name=sale.customer_name,
        created_at=sale.created_at,
    )


async def get_sale(db: AsyncSession, sale_id: int) -> Sale | None:
    # populate_existing: always read what is really in the database, never a stale copy.
    result = await db.execute(
        select(Sale).where(Sale.id == sale_id).execution_options(populate_existing=True)
    )
    return result.unique().scalar_one_or_none()


async def create_sale(db: AsyncSession, cashier: User, data: SaleCreate) -> SaleReceipt:
    # The same product may appear twice in a cart: add the quantities together.
    wanted: dict[int, int] = {}
    for item in data.items:
        wanted[item.product_id] = wanted.get(item.product_id, 0) + item.quantity

    sale_items: list[SaleItem] = []
    # Lock products in increasing id order so two carts can never deadlock each other.
    for product_id in sorted(wanted):
        quantity = wanted[product_id]
        try:
            product = await adjust_stock(db, product_id, delta=-quantity, reason="sale")
        except ProductNotFoundError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {product_id} not found"
            ) from None
        except InsufficientStockError:
            # Undo the items already taken from stock earlier in this cart.
            name = (await db.get(Product, product_id)).name
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"Not enough stock for {name}"
            ) from None

        if not product.is_active:
            name = product.name  # read it BEFORE rollback(), which expires every loaded object
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{name} is not available for sale",
            )

        # Price and cost are read from the row we just locked, and saved on the line.
        sale_items.append(
            SaleItem(
                product_id=product_id,
                quantity=quantity,
                unit_price=product.sell_price,
                unit_cost=product.cost_price,
                subtotal=round(quantity * product.sell_price, 2),
            )
        )

    sale = Sale(
        cashier_id=cashier.id,
        total_amount=round(sum(i.subtotal for i in sale_items), 2),
        payment_method=data.payment_method,
        customer_name=data.customer_name,
        items=sale_items,
    )
    db.add(sale)
    await db.commit()  # the ONE commit: stock changes + sale + sale lines together

    created = await get_sale(db, sale.id)
    assert created is not None
    return to_receipt(created)


def _day_start(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


async def list_sales(
    db: AsyncSession, date_from: date | None = None, date_to: date | None = None
) -> list[SaleReceipt]:
    query = select(Sale)
    if date_from is not None:
        query = query.where(Sale.created_at >= _day_start(date_from))
    if date_to is not None:  # date_to is inclusive
        query = query.where(Sale.created_at < _day_start(date_to + timedelta(days=1)))
    result = await db.execute(query.order_by(Sale.id.desc()))
    return [to_receipt(s) for s in result.unique().scalars().all()]
