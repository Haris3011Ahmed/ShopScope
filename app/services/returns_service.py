"""Returns reverse part of a sale and restore stock, atomically."""
from sqlalchemy import func, select
from app.models import Return, ReturnItem, Sale, SaleItem, User
from app.services.sales_service import PAYMENT_METHODS, open_shift
from app.services.stock_service import ProductNotFoundError, adjust_stock

TOO_MANY = "Return quantity exceeds original sale"

class ReturnValidationError(Exception): pass


def to_return_dict(ret: Return):
    return {
        "id": ret.id,
        "sale_id": ret.sale_id,
        "items": [{"product_id": row.product_id, "quantity": row.quantity}
                  for row in sorted(ret.items, key=lambda item: item.id)],
        "reason": ret.reason,
        "refund_amount": ret.refund_amount,
        "refund_method": ret.refund_method,
        "created_at": ret.created_at,
    }


def _sum_by_product(db_session, query):
    result = db_session.execute(query)
    return {product_id: int(total) for product_id, total in result.all()}


def create_return(db_session, user: User, values: dict):
    sale_id = int(values["sale_id"])
    locked = db_session.execute(select(Sale.id).where(Sale.id == sale_id).with_for_update(of=Sale))
    if locked.scalar_one_or_none() is None:
        raise LookupError("Sale not found")

    wanted = {}
    for item in values.get("items", []):
        product_id, quantity = int(item["product_id"]), int(item["quantity"])
        if quantity <= 0:
            db_session.rollback()
            raise ReturnValidationError("Return quantities must be positive")
        wanted[product_id] = wanted.get(product_id, 0) + quantity
    if not wanted:
        db_session.rollback()
        raise ReturnValidationError("A return must contain at least one item")

    sold = _sum_by_product(db_session, select(SaleItem.product_id, func.sum(SaleItem.quantity))
                           .where(SaleItem.sale_id == sale_id).group_by(SaleItem.product_id))
    returned = _sum_by_product(db_session, select(ReturnItem.product_id, func.sum(ReturnItem.quantity))
                               .join(Return, Return.id == ReturnItem.return_id)
                               .where(Return.sale_id == sale_id).group_by(ReturnItem.product_id))
    for product_id, quantity in wanted.items():
        if quantity > sold.get(product_id, 0) - returned.get(product_id, 0):
            db_session.rollback()
            raise ReturnValidationError(TOO_MANY)
    refund_method = values.get("refund_method") or "cash"
    if refund_method not in PAYMENT_METHODS:
        db_session.rollback()
        raise ReturnValidationError("Choose how the money is given back.")

    # Refund what the customer actually paid per unit (after discounts, including tax).
    paid = {product_id: (int(qty), float(total)) for product_id, qty, total in db_session.execute(
        select(SaleItem.product_id, func.sum(SaleItem.quantity), func.sum(SaleItem.subtotal))
        .where(SaleItem.sale_id == sale_id).group_by(SaleItem.product_id))}
    refund = 0.0
    for product_id, quantity in wanted.items():
        sold_qty, sold_total = paid[product_id]
        if quantity == sold_qty - returned.get(product_id, 0):
            # Last units of the line: refund whatever is left, so rounding never leaves cents behind.
            earlier = returned.get(product_id, 0) * sold_total / sold_qty
            refund += sold_total - round(earlier, 2)
        else:
            refund += round(quantity * sold_total / sold_qty, 2)

    for product_id in sorted(wanted):
        try:
            adjust_stock(db_session, product_id, delta=wanted[product_id], reason="return")
        except ProductNotFoundError:
            db_session.rollback()
            raise

    shift = open_shift(db_session)
    ret = Return(
        sale_id=sale_id,
        processed_by=user.id,
        reason=values.get("reason"),
        refund_amount=round(refund, 2),
        refund_method=refund_method,
        shift_id=shift.id if shift else None,
        items=[ReturnItem(product_id=pid, quantity=qty) for pid, qty in sorted(wanted.items())],
    )
    db_session.add(ret)
    db_session.commit()
    return to_return_dict(ret)


def list_returns(db_session, sale_id=None, limit=None):
    query = select(Return)
    if sale_id is not None:
        query = query.where(Return.sale_id == sale_id)
    query = query.order_by(Return.id.desc())
    if limit:
        query = query.limit(limit)
    return [to_return_dict(row) for row in db_session.execute(query).scalars().all()]
