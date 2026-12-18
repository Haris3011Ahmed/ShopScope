"""Purchase receiving, purchase orders and weighted-average costing. Attribution: Yousaf."""
from datetime import UTC, date, datetime

from sqlalchemy import select

from app.models import Product, Purchase, PurchaseOrder, PurchaseOrderItem, Supplier, User
from app.models.purchase_order import PO_CANCELLED, PO_DRAFT, PO_ORDERED, PO_PARTIAL, PO_RECEIVED
from app.services.costing_service import average_costs
from app.services.stock_service import ProductNotFoundError, adjust_stock

MAX_QUANTITY = 1_000_000
MAX_ORDER_LINES = 200


class InvalidQuantityError(Exception): pass
class InactiveProductError(Exception): pass
class PurchaseOrderError(ValueError): pass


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
    supplier_id = values.get("supplier_id")
    supplier_name = values.get("supplier")
    if supplier_id:
        supplier = db_session.get(Supplier, int(supplier_id))
        if supplier is None:
            raise ValueError("Supplier not found")
        supplier_name = supplier.name

    # adjust_stock locks the product row and only flushes; this service commits once.
    product = adjust_stock(db_session, product.id, delta=quantity, reason="purchase")
    stock_before = product.stock_quantity - quantity
    product.cost_price = average_costs([(product.id, stock_before, product.cost_price, quantity, unit_cost)])[0]
    purchase = Purchase(
        product_id=product.id,
        quantity=quantity,
        unit_cost=unit_cost,
        supplier=supplier_name,
        supplier_id=int(supplier_id) if supplier_id else None,
        note=values.get("note"),
        created_by=user.id,
    )
    db_session.add(purchase)
    db_session.commit()
    return purchase, product


def list_purchases(db_session, product_id=None, limit=None):
    query = select(Purchase)
    if product_id is not None:
        query = query.where(Purchase.product_id == product_id)
    query = query.order_by(Purchase.id.desc())
    if limit:
        query = query.limit(limit)
    return list(db_session.execute(query).scalars().all())


# ------------------------------------------------------------ purchase orders

def _order_lines(db_session, raw_lines):
    lines = []
    for product_id, quantity, unit_cost in raw_lines:
        product = db_session.get(Product, int(product_id))
        if product is None or not product.is_active:
            raise PurchaseOrderError("Every line needs an active product.")
        if not 1 <= int(quantity) <= MAX_QUANTITY:
            raise PurchaseOrderError("Order quantities must be from 1 to 1,000,000.")
        if not 0 <= float(unit_cost) <= 100_000_000:
            raise PurchaseOrderError("Unit costs must be between 0 and 100,000,000.")
        lines.append(PurchaseOrderItem(product_id=product.id, quantity_ordered=int(quantity),
                                       unit_cost=float(unit_cost)))
    if not lines:
        raise PurchaseOrderError("Add at least one product to the order.")
    if len(lines) > MAX_ORDER_LINES:
        raise PurchaseOrderError(f"An order can have at most {MAX_ORDER_LINES} lines.")
    return lines


def create_order(db_session, user: User, supplier_id: int | None, raw_lines, *, expected: date | None = None,
                 note: str | None = None, place: bool = False) -> PurchaseOrder:
    if supplier_id is not None and db_session.get(Supplier, supplier_id) is None:
        raise PurchaseOrderError("Supplier not found.")
    order = PurchaseOrder(supplier_id=supplier_id, created_by=user.id, expected_date=expected, note=note,
                          status=PO_ORDERED if place else PO_DRAFT,
                          ordered_at=datetime.now(UTC) if place else None,
                          items=_order_lines(db_session, raw_lines))
    db_session.add(order)
    db_session.commit()
    return order


def place_order(db_session, order: PurchaseOrder) -> None:
    if order.status != PO_DRAFT:
        raise PurchaseOrderError("Only draft orders can be placed.")
    order.status = PO_ORDERED
    order.ordered_at = datetime.now(UTC)
    db_session.commit()


def cancel_order(db_session, order: PurchaseOrder) -> None:
    if order.status not in (PO_DRAFT, PO_ORDERED):
        raise PurchaseOrderError("Orders that have started arriving cannot be cancelled; receive or close them instead.")
    order.status = PO_CANCELLED
    db_session.commit()


def receive_order(db_session, user: User, order: PurchaseOrder, received: dict[int, int],
                  costs: dict[int, float] | None = None) -> int:
    """Receive some or all of an order's outstanding units. Returns the number of units received.

    `received` maps order line id -> quantity arriving now; `costs` may override the line's unit cost
    (the invoice price can differ from the order). Stock, average costs, purchase records and the
    order's status change in one transaction.
    """
    if order.status not in (PO_ORDERED, PO_PARTIAL, PO_DRAFT):
        raise PurchaseOrderError("This order is closed.")
    costs = costs or {}
    lines = {line.id: line for line in order.items}
    arriving = []
    for line_id, quantity in received.items():
        line = lines.get(line_id)
        if line is None:
            raise PurchaseOrderError("That line is not on this order.")
        if quantity < 0 or quantity > line.outstanding:
            raise PurchaseOrderError(f"{line.product.name}: receive between 0 and {line.outstanding} units.")
        if quantity:
            unit_cost = float(costs.get(line_id, line.unit_cost))
            if not 0 <= unit_cost <= 100_000_000:
                raise PurchaseOrderError("Unit costs must be between 0 and 100,000,000.")
            arriving.append((line, quantity, unit_cost))
    if not arriving:
        raise PurchaseOrderError("Enter how many units arrived.")

    # Lock products in id order (as checkout does), then cost every line in one engine run.
    arriving.sort(key=lambda item: item[0].product_id)
    receipts, products = [], {}
    for line, quantity, unit_cost in arriving:
        if line.product_id not in products:
            product = adjust_stock(db_session, line.product_id, delta=0, reason="purchase")
            products[line.product_id] = (product, product.stock_quantity, float(product.cost_price or 0))
        product, stock, average = products[line.product_id]
        receipts.append((product.id, stock, average, quantity, unit_cost))
    averages = average_costs(receipts)
    supplier = order.supplier
    total = 0
    for (line, quantity, unit_cost), average in zip(arriving, averages):
        product = adjust_stock(db_session, line.product_id, delta=quantity, reason="purchase")
        product.cost_price = average
        line.quantity_received += quantity
        if unit_cost != float(line.unit_cost) and line.quantity_received == quantity:
            line.unit_cost = unit_cost
        db_session.add(Purchase(product_id=line.product_id, quantity=quantity, unit_cost=unit_cost,
                                supplier=supplier.name if supplier else None,
                                supplier_id=order.supplier_id, order_id=order.id,
                                note=f"Purchase order #{order.id}", created_by=user.id))
        total += quantity
    if order.ordered_at is None:
        order.ordered_at = datetime.now(UTC)
    if all(line.outstanding == 0 for line in order.items):
        order.status = PO_RECEIVED
        order.received_at = datetime.now(UTC)
    else:
        order.status = PO_PARTIAL
    db_session.commit()
    return total


def close_order(db_session, order: PurchaseOrder) -> None:
    """Stop waiting for the rest of a partly received order."""
    if order.status != PO_PARTIAL:
        raise PurchaseOrderError("Only partly received orders can be closed.")
    order.status = PO_RECEIVED
    order.received_at = datetime.now(UTC)
    db_session.commit()


def list_orders(db_session, status: str | None = None):
    query = select(PurchaseOrder).order_by(PurchaseOrder.id.desc())
    if status:
        query = query.where(PurchaseOrder.status == status)
    return list(db_session.execute(query).unique().scalars().all())
