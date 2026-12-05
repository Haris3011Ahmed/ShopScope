"""THE ONLY place allowed to change Product.stock_quantity.

Used by: sales (negative delta), returns (positive delta) and purchases (positive delta).

Transaction rule (agreed with Yousaf, see DECISIONS.md item 1):
  * `adjust_stock` locks the product row, changes the number and FLUSHES.
  * It NEVER commits. The caller (sale / return / purchase service) commits ONCE at
    the very end, so a failed multi-item operation saves nothing.
  * The row lock is held until the caller commits or rolls back, so two concurrent
    requests can never both sell the last unit.

Callers that touch several products must call this in increasing product_id order,
otherwise two carts can deadlock each other (DECISIONS.md item 3).
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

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


async def adjust_stock(db: AsyncSession, product_id: int, delta: int, reason: str) -> Product:
    """Add `delta` to the product's stock (negative delta subtracts) and return the product.

    Raises:
      ValueError                -> `reason` is not one of REASONS (a bug in the caller)
      ProductNotFoundError      -> no product with this id
      InsufficientStockError    -> the result would be below zero; nothing was changed
    """
    if reason not in REASONS:
        raise ValueError(f"Unknown reason {reason!r}. Valid reasons: {REASONS}")

    # FOR UPDATE: any other transaction asking for this row waits here until we commit or
    # roll back. `of=Product` is needed because Product eagerly joins Category, and
    # Postgres refuses FOR UPDATE on the nullable side of an outer join.
    # `populate_existing` makes sure we see the freshly locked values, not a stale copy
    # that this session loaded earlier.
    result = await db.execute(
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
        # Never clamp to zero: the caller must know the operation failed.
        raise InsufficientStockError(product_id, requested=-delta, available=current)

    product.stock_quantity = new_quantity
    await db.flush()
    # The database sets updated_at itself; reload so no attribute is left expired
    # (touching an expired attribute in async code raises MissingGreenlet).
    await db.refresh(product)
    return product
