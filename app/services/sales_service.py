"""POS checkout. All stock deductions, sale header and lines commit atomically."""
from datetime import UTC, date, datetime, time, timedelta
from sqlalchemy import select
from app.models import Product, Sale, SaleItem, User
from app.services.stock_service import InsufficientStockError, ProductNotFoundError, adjust_stock


class SaleValidationError(Exception): pass


def to_receipt(sale: Sale):
    return {
        "id": sale.id,
        "cashier_name": sale.cashier.full_name,
        "cashier_username": sale.cashier.username,
        "items": [
            {"product_id": item.product_id, "product_name": item.product.name, "quantity": item.quantity,
             "unit_price": item.unit_price, "subtotal": item.subtotal}
            for item in sorted(sale.items, key=lambda row: row.id)
        ],
        "total_amount": sale.total_amount,
        "payment_method": sale.payment_method,
        "customer_name": sale.customer_name,
        "created_at": sale.created_at,
    }


def get_sale(db_session, sale_id):
    result = db_session.execute(
        select(Sale).where(Sale.id == sale_id).execution_options(populate_existing=True)
    )
    return result.unique().scalar_one_or_none()


def create_sale(db_session, cashier: User, values: dict):
    wanted = {}
    for item in values.get("items", []):
        product_id, quantity = int(item["product_id"]), int(item["quantity"])
        if quantity <= 0:
            raise SaleValidationError("Sale quantities must be positive")
        wanted[product_id] = wanted.get(product_id, 0) + quantity
    if not wanted:
        raise SaleValidationError("A sale must contain at least one item")

    sale_items = []
    # Increasing id order prevents deadlocks between concurrent carts.
    for product_id in sorted(wanted):
        quantity = wanted[product_id]
        try:
            product = adjust_stock(db_session, product_id, delta=-quantity, reason="sale")
        except (ProductNotFoundError, InsufficientStockError):
            db_session.rollback()
            raise
        if not product.is_active:
            db_session.rollback()
            raise SaleValidationError(f"{product.name} is not available for sale")
        sale_items.append(SaleItem(
            product_id=product_id,
            quantity=quantity,
            unit_price=product.sell_price,
            unit_cost=product.cost_price,
            subtotal=round(quantity * product.sell_price, 2),
        ))

    sale = Sale(
        cashier_id=cashier.id,
        total_amount=round(sum(item.subtotal for item in sale_items), 2),
        payment_method=values["payment_method"],
        customer_name=values.get("customer_name"),
        items=sale_items,
    )
    db_session.add(sale)
    db_session.commit()
    created = get_sale(db_session, sale.id)
    return to_receipt(created)


def _day_start(day: date):
    return datetime.combine(day, time.min, tzinfo=UTC)


def list_sales(db_session, date_from=None, date_to=None):
    query = select(Sale)
    if date_from is not None:
        query = query.where(Sale.created_at >= _day_start(date_from))
    if date_to is not None:
        query = query.where(Sale.created_at < _day_start(date_to + timedelta(days=1)))
    rows = db_session.execute(query.order_by(Sale.id.desc())).unique().scalars().all()
    return [to_receipt(row) for row in rows]
