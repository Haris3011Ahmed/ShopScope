"""The only service allowed to change Product.stock_quantity.

Adapted from Haris's original stock manager. This function flushes but NEVER commits;
its caller owns the transaction and must commit once after the complete business action.
"""
from sqlalchemy import select

from app.models import Product

REASONS = ("purchase", "sale", "return", "adjustment")


class InsufficientStockError(Exception):
    def __init__(self, product_id: int, requested: int, available: int) -> None:
        self.product_id = product_id
        self.requested = requested
        self.available = available
        super().__init__(
            f"Insufficient stock for product {product_id}: "
            f"requested {requested}, available {available}"
        )


class ProductNotFoundError(Exception):
    def __init__(self, product_id: int) -> None:
        self.product_id = product_id
        super().__init__(f"Product {product_id} not found")


def adjust_stock(db_session, product_id: int, delta: int, reason: str) -> Product:
    """Lock a product row, apply a stock delta, and flush without committing."""
    if reason not in REASONS:
        raise ValueError(f"Unknown reason {reason!r}. Valid reasons: {REASONS}")

    result = db_session.execute(
        select(Product)
        .where(Product.id == product_id)
        .with_for_update(of=Product)
        .execution_options(populate_existing=True)
    )
    product = result.scalar_one_or_none()
    if product is None:
        raise ProductNotFoundError(product_id)

    current = product.stock_quantity
    new_quantity = current + delta
    if new_quantity < 0:
        raise InsufficientStockError(product_id, requested=-delta, available=current)

    product.stock_quantity = new_quantity
    db_session.flush()
    return product
