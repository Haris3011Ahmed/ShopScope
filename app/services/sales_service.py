"""POS checkout. All stock deductions, sale header and lines commit atomically.

The till's arithmetic (discounts, tax, change) is done by the C++ engine's cart
module; this service stores exactly what it returns.
"""
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.models import Business, Customer, Sale, SaleItem, Shift, User
from app.services import engine
from app.services.stock_service import InsufficientStockError, ProductNotFoundError, adjust_stock
from app.tenancy import current_business_id

PAYMENT_METHODS = {"cash": "Cash", "card": "Card", "mobile": "Mobile wallet", "bank": "Bank transfer"}
DISCOUNT_KINDS = ("none", "percent", "amount")


class SaleValidationError(Exception): pass


def to_receipt(sale: Sale):
    return {
        "id": sale.id,
        "cashier_name": sale.cashier.full_name,
        "cashier_username": sale.cashier.username,
        "items": [
            {"product_id": item.product_id, "product_name": item.product.name, "quantity": item.quantity,
             "unit_price": item.unit_price, "subtotal": item.subtotal, "discount": item.discount_amount or 0,
             "tax": item.tax_amount or 0, "unit": item.product.unit, "sku": item.product.sku}
            for item in sorted(sale.items, key=lambda row: row.id)
        ],
        "gross": sale.subtotal or sale.total_amount,
        "discount": sale.discount_amount or 0,
        "tax": sale.tax_amount or 0,
        "total_amount": sale.total_amount,
        "tendered": sale.amount_tendered,
        "change": sale.change_due,
        "payment_method": sale.payment_method,
        "payment_label": PAYMENT_METHODS.get(sale.payment_method, sale.payment_method.title()),
        "customer_name": sale.customer_name,
        "customer_id": sale.customer_id,
        "note": sale.note,
        "created_at": sale.created_at,
    }


def get_sale(db_session, sale_id):
    result = db_session.execute(
        select(Sale).where(Sale.id == sale_id).execution_options(populate_existing=True)
    )
    return result.unique().scalar_one_or_none()


def open_shift(db_session):
    """The store's open till shift, if any (one till per store)."""
    return db_session.execute(select(Shift).where(Shift.closed_at.is_(None)).order_by(Shift.id.desc())).scalars().first()


def _number(value, default=0.0):
    if value in (None, ""):
        return default
    return float(value)


def quote(lines: list[dict], *, prices_include_tax: bool, discount_kind: str = "none", discount_value: float = 0,
          payment_method: str = "cash", tendered: float | None = None) -> dict:
    """Run the engine's cart module. Each line: product_id, quantity, unit_price, discount_percent, tax_rate."""
    if discount_kind not in DISCOUNT_KINDS:
        raise SaleValidationError("Choose a valid cart discount.")
    rows = [f"settings\t{1 if prices_include_tax else 0}\t{discount_kind}\t{float(discount_value):.4f}\t"
            f"{payment_method}\t{'' if tendered is None else f'{float(tendered):.4f}'}"]
    for line in lines:
        rows.append(f"line\t{line['product_id']}\t{line['quantity']}\t{float(line['unit_price']):.4f}\t"
                    f"{float(line.get('discount_percent') or 0):.4f}\t{float(line.get('tax_rate') or 0):.4f}")
    result = engine.run("cart", input_name="cart.tsv", input_bytes=("\n".join(rows) + "\n").encode("utf-8"))
    if result.code != engine.EXIT_OK:
        raise SaleValidationError(" ".join(result.errors))
    out = {"lines": [], "total": None}
    for fields in engine.tsv_rows(result.output):
        if fields[0] == "line":
            _, pid, qty, price, gross, discount, paid, tax = fields
            out["lines"].append({"product_id": int(pid), "quantity": int(qty), "unit_price": float(price),
                                 "gross": float(gross), "discount": float(discount), "paid": float(paid),
                                 "tax": float(tax)})
        elif fields[0] == "total":
            _, gross, discount, tax, due, tendered_out, change = fields
            out["total"] = {"gross": float(gross), "discount": float(discount), "tax": float(tax),
                            "due": float(due), "tendered": float(tendered_out), "change": float(change)}
    return out


def create_sale(db_session, cashier: User, values: dict):
    """Values: items [{product_id, quantity, discount_percent?}], payment_method, and optionally
    customer_id, customer_name, note, discount_kind / discount_value (whole cart), tendered (cash)."""
    wanted: dict[int, list] = {}
    for item in values.get("items", []):
        product_id, quantity = int(item["product_id"]), int(item["quantity"])
        if quantity <= 0:
            raise SaleValidationError("Sale quantities must be positive")
        discount = _number(item.get("discount_percent"))
        if not 0 <= discount <= 100:
            raise SaleValidationError("Line discounts must be from 0% to 100%.")
        entry = wanted.setdefault(product_id, [0, discount])
        entry[0] += quantity
        entry[1] = max(entry[1], discount)
    if not wanted:
        raise SaleValidationError("A sale must contain at least one item")
    payment_method = values.get("payment_method") or "cash"
    if payment_method not in PAYMENT_METHODS:
        raise SaleValidationError("Choose a payment method.")
    customer_id = values.get("customer_id")
    customer_name = values.get("customer_name")
    if customer_id:
        customer = db_session.get(Customer, int(customer_id))
        if customer is None:
            raise SaleValidationError("That customer could not be found.")
        customer_id, customer_name = customer.id, customer.name
    else:
        customer_id = None
    store = db_session.get(Business, current_business_id()) if current_business_id() else None
    include_tax = bool(store.prices_include_tax) if store is not None else True

    products = {}
    # Increasing id order prevents deadlocks between concurrent carts.
    for product_id in sorted(wanted):
        quantity = wanted[product_id][0]
        try:
            product = adjust_stock(db_session, product_id, delta=-quantity, reason="sale")
        except (ProductNotFoundError, InsufficientStockError):
            db_session.rollback()
            raise
        if not product.is_active:
            db_session.rollback()
            raise SaleValidationError(f"{product.name} is not available for sale")
        products[product_id] = product

    tendered = values.get("tendered")
    try:
        priced = quote([{"product_id": pid, "quantity": wanted[pid][0], "unit_price": products[pid].sell_price,
                         "discount_percent": wanted[pid][1], "tax_rate": products[pid].tax_rate or 0}
                        for pid in sorted(wanted)],
                       prices_include_tax=include_tax, discount_kind=values.get("discount_kind") or "none",
                       discount_value=_number(values.get("discount_value")), payment_method=payment_method,
                       tendered=_number(tendered) if tendered not in (None, "") else None)
    except (SaleValidationError, engine.EngineUnavailableError):
        db_session.rollback()
        raise

    sale_items = [SaleItem(product_id=line["product_id"], quantity=line["quantity"],
                           unit_price=products[line["product_id"]].sell_price,
                           unit_cost=products[line["product_id"]].cost_price,
                           subtotal=line["paid"], discount_amount=line["discount"], tax_amount=line["tax"])
                  for line in priced["lines"]]
    total = priced["total"]
    shift = open_shift(db_session)
    sale = Sale(
        cashier_id=cashier.id,
        total_amount=total["due"],
        subtotal=total["gross"],
        discount_amount=total["discount"],
        tax_amount=total["tax"],
        amount_tendered=total["tendered"] if payment_method == "cash" else None,
        change_due=total["change"] if payment_method == "cash" else None,
        payment_method=payment_method,
        customer_id=customer_id,
        customer_name=customer_name,
        note=values.get("note"),
        shift_id=shift.id if shift else None,
        items=sale_items,
    )
    db_session.add(sale)
    db_session.commit()
    created = get_sale(db_session, sale.id)
    return to_receipt(created)


def _day_start(day: date, tz: ZoneInfo):
    return datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC)


def list_sales(db_session, date_from=None, date_to=None, *, tz_name: str = "UTC", cashier_id=None,
               payment_method=None, customer_id=None, search=None, limit=500):
    """Sales newest first. Dates are the store's local calendar days."""
    tz = ZoneInfo(tz_name)
    query = select(Sale)
    if date_from is not None:
        query = query.where(Sale.created_at >= _day_start(date_from, tz))
    if date_to is not None:
        query = query.where(Sale.created_at < _day_start(date_to + timedelta(days=1), tz))
    if cashier_id:
        query = query.where(Sale.cashier_id == cashier_id)
    if payment_method:
        query = query.where(Sale.payment_method == payment_method)
    if customer_id:
        query = query.where(Sale.customer_id == customer_id)
    if search:
        term = search.strip()
        if term.lstrip("#").isdigit():
            query = query.where(Sale.id == int(term.lstrip("#")))
        else:
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            query = query.where(Sale.customer_name.ilike(f"%{escaped}%", escape="\\"))
    rows = db_session.execute(query.order_by(Sale.id.desc()).limit(limit)).unique().scalars().all()
    return [to_receipt(row) for row in rows]
