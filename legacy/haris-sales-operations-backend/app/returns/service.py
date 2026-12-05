"""Customer returns: reverse part of a sale and put the stock back."""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Return, ReturnItem, Sale, SaleItem, User
from app.returns.schemas import ReturnCreate, ReturnItemOut, ReturnOut
from app.transactions.stock_manager import ProductNotFoundError, adjust_stock

TOO_MANY = "Return quantity exceeds original sale"


def to_out(ret: Return) -> ReturnOut:
    return ReturnOut(
        id=ret.id,
        sale_id=ret.sale_id,
        items=[
            ReturnItemOut(product_id=i.product_id, quantity=i.quantity)
            for i in sorted(ret.items, key=lambda i: i.id)
        ],
        reason=ret.reason,
        created_at=ret.created_at,
    )


async def get_return(db: AsyncSession, return_id: int) -> Return | None:
    result = await db.execute(
        select(Return).where(Return.id == return_id).execution_options(populate_existing=True)
    )
    return result.scalar_one_or_none()


async def _sum_by_product(db: AsyncSession, query) -> dict[int, int]:
    result = await db.execute(query)
    return {product_id: int(total) for product_id, total in result.all()}


async def create_return(db: AsyncSession, user: User, data: ReturnCreate) -> ReturnOut:
    # Lock the sale row first: two returns for the same sale at the same moment must take
    # turns, otherwise both could pass the limit check below and together return too much.
    locked = await db.execute(
        select(Sale.id).where(Sale.id == data.sale_id).with_for_update(of=Sale)
    )
    if locked.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")

    wanted: dict[int, int] = {}
    for item in data.items:
        wanted[item.product_id] = wanted.get(item.product_id, 0) + item.quantity

    sold = await _sum_by_product(
        db,
        select(SaleItem.product_id, func.sum(SaleItem.quantity))
        .where(SaleItem.sale_id == data.sale_id)
        .group_by(SaleItem.product_id),
    )
    # Earlier returns count too: allowed = sold - already returned.
    returned = await _sum_by_product(
        db,
        select(ReturnItem.product_id, func.sum(ReturnItem.quantity))
        .join(Return, Return.id == ReturnItem.return_id)
        .where(Return.sale_id == data.sale_id)
        .group_by(ReturnItem.product_id),
    )
    for product_id, quantity in wanted.items():
        if quantity > sold.get(product_id, 0) - returned.get(product_id, 0):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=TOO_MANY)

    # Increasing product_id order, same deadlock rule as sales.
    for product_id in sorted(wanted):
        try:
            await adjust_stock(db, product_id, delta=wanted[product_id], reason="return")
        except ProductNotFoundError:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=f"Product {product_id} not found"
            ) from None

    ret = Return(
        sale_id=data.sale_id,
        processed_by=user.id,
        reason=data.reason,
        items=[ReturnItem(product_id=pid, quantity=qty) for pid, qty in sorted(wanted.items())],
    )
    db.add(ret)
    await db.commit()  # the ONE commit: stock back + return rows together

    created = await get_return(db, ret.id)
    assert created is not None
    return to_out(created)


async def list_returns(db: AsyncSession, sale_id: int | None = None) -> list[ReturnOut]:
    query = select(Return)
    if sale_id is not None:
        query = query.where(Return.sale_id == sale_id)
    result = await db.execute(query.order_by(Return.id.desc()))
    return [to_out(r) for r in result.scalars().all()]
