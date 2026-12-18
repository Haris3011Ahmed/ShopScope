"""The only service allowed to change Product.stock_quantity.

Adapted from Haris's original stock manager. These functions flush but NEVER commit,
except `record_adjustment`, which is a complete business action on its own.
"""
from __future__ import annotations

from sqlalchemy import literal, select, union_all

from app.tenancy import current_business_id
from app.models import (ADJUSTMENT_REASONS, Product, Purchase, Return, ReturnItem, Sale, SaleItem,
                        StockAdjustment, User)

REASONS = ("purchase", "sale", "return", "adjustment")
MAX_ADJUSTMENT = 1_000_000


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


class AdjustmentError(ValueError):
    pass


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


def record_adjustment(db_session, user: User, product_id: int, *, change: int | None = None,
                      counted: int | None = None, reason: str, note: str | None = None, commit: bool = True):
    """Change stock outside sales and purchases, and keep a record of why.

    Give either `change` (+3 found, -2 damaged) or `counted` (the number on the shelf after a count).
    Returns the adjustment, or None when a count matched the system.
    """
    if reason not in ADJUSTMENT_REASONS:
        raise AdjustmentError("Choose a reason for the adjustment.")
    if note and len(note) > 300:
        raise AdjustmentError("Notes must be 300 characters or fewer.")
    product = adjust_stock(db_session, product_id, delta=0, reason="adjustment")
    if counted is not None:
        if not 0 <= counted <= MAX_ADJUSTMENT:
            raise AdjustmentError("Counted stock must be from 0 to 1,000,000.")
        change = counted - product.stock_quantity
        if change == 0:
            return None
    if change is None or change == 0 or abs(change) > MAX_ADJUSTMENT:
        raise AdjustmentError("Enter how many units to add or remove.")
    try:
        product = adjust_stock(db_session, product_id, delta=change, reason="adjustment")
    except InsufficientStockError:
        raise AdjustmentError(f"{product.name} has only {product.stock_quantity} in stock.") from None
    adjustment = StockAdjustment(product_id=product_id, quantity=change, stock_after=product.stock_quantity,
                                 reason=reason, note=note, unit_cost=float(product.cost_price or 0),
                                 created_by=user.id)
    db_session.add(adjustment)
    if commit:
        db_session.commit()
    return adjustment


def movement_history(db_session, product_id: int | None = None, limit: int = 200) -> list[dict]:
    """Every stock movement (sales, returns, purchases, adjustments), newest first."""
    sales = (select(Sale.created_at.label("at"), SaleItem.product_id.label("product_id"),
                    (-SaleItem.quantity).label("change"), literal("sale").label("kind"),
                    Sale.id.label("ref"), Sale.cashier_id.label("user_id"), literal(None).label("detail"))
             .join(Sale, Sale.id == SaleItem.sale_id))
    returns = (select(Return.created_at, ReturnItem.product_id, ReturnItem.quantity, literal("return"),
                      Return.sale_id, Return.processed_by, Return.reason)
               .join(Return, Return.id == ReturnItem.return_id))
    purchases = select(Purchase.created_at, Purchase.product_id, Purchase.quantity, literal("purchase"),
                       Purchase.order_id, Purchase.created_by, Purchase.supplier)
    adjustments = select(StockAdjustment.created_at, StockAdjustment.product_id, StockAdjustment.quantity,
                         StockAdjustment.reason, StockAdjustment.id, StockAdjustment.created_by, StockAdjustment.note)
    # Filter each part to the current store explicitly: the automatic filter is not relied on inside UNIONs.
    business_id = current_business_id()
    parts = [sales.where(SaleItem.business_id == business_id), returns.where(ReturnItem.business_id == business_id),
             purchases.where(Purchase.business_id == business_id),
             adjustments.where(StockAdjustment.business_id == business_id)]
    if product_id is not None:
        columns = (SaleItem.product_id, ReturnItem.product_id, Purchase.product_id, StockAdjustment.product_id)
        parts = [part.where(column == product_id) for part, column in zip(parts, columns)]
    combined = union_all(*parts).subquery()
    rows = db_session.execute(select(combined).order_by(combined.c.at.desc()).limit(limit)).all()
    products = dict(db_session.execute(select(Product.id, Product.name)).all())
    users = dict(db_session.execute(select(User.id, User.full_name)).all())
    history = []
    for at, pid, change, kind, ref, user_id, detail in rows:
        label = {"sale": "Sale", "return": "Customer return", "purchase": "Received"}.get(
            kind, ADJUSTMENT_REASONS.get(kind, kind))
        history.append({"at": at, "product_id": pid, "product": products.get(pid, f"#{pid}"), "change": change,
                        "kind": kind if kind in ("sale", "return", "purchase") else "adjustment",
                        "label": label, "ref": ref, "user": users.get(user_id, ""), "detail": detail})
    return history
