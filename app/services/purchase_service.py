"""Purchase receiving and weighted-average costing. Attribution: Yousaf."""
from sqlalchemy import select
from app.models import Product, Purchase, User
from app.services.costing_service import recalculate_average_cost
from app.services.stock_service import ProductNotFoundError, adjust_stock

MAX_QUANTITY = 1_000_000

class InvalidQuantityError(Exception): pass
class InactiveProductError(Exception): pass


def record_purchase(db_session, user: User, values: dict):
    quantity = int(values["quantity"])
    unit_cost = float(values["unit_cost"])
    if not 1 <= quantity <= MAX_QUANTITY:
        raise InvalidQuantityError
    if unit_cost < 0:
        raise ValueError("Purchase unit cost cannot be negative")
    product = db_session.get(Product, int(values["product_id"]))
    if product is None:
        raise ProductNotFoundError(int(values["product_id"]))
    if not product.is_active:
        raise InactiveProductError

    # adjust_stock locks the product row and only flushes; this service commits once.
    product = adjust_stock(db_session, product.id, delta=quantity, reason="purchase")
    stock_before = product.stock_quantity - quantity
    product.cost_price = recalculate_average_cost(stock_before, product.cost_price, quantity, unit_cost)
    purchase = Purchase(
        product_id=product.id,
        quantity=quantity,
        unit_cost=unit_cost,
        supplier=values.get("supplier"),
        note=values.get("note"),
        created_by=user.id,
    )
    db_session.add(purchase)
    db_session.commit()
    return purchase, product


def list_purchases(db_session, product_id=None):
    query = select(Purchase)
    if product_id is not None:
        query = query.where(Purchase.product_id == product_id)
    return list(db_session.execute(query.order_by(Purchase.id.desc())).scalars().all())
