"""Import historical (demo) sales receipts from a CSV file.

Each row is one line of a receipt. Rows that share a receipt_key form one sale.
Stock quantities are not changed: these are past sales, already reflected in
the stock levels of the imported catalog.

Columns (header names are case-insensitive):
    receipt_key       required  groups rows into one receipt
    sold_at           required  ISO 8601 date-time, e.g. 2026-09-27T10:51:44+05:00
    product_name      required  must match an existing product name
    quantity          required  whole number from 1 to 10,000
    unit_price        optional  defaults to the product's current sell price
    cashier_username  optional  defaults to the owner running the import
    customer_name     optional
    payment_method    optional  cash or card (default cash)
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select

from app.models import Product, Sale, SaleItem, User

MAX_RECEIPTS = 5000
MAX_ROWS = 50000
REQUIRED = ("receipt_key", "sold_at", "product_name", "quantity")


class SalesImportError(ValueError):
    pass


@dataclass
class _Receipt:
    key: str
    sold_at: datetime
    cashier_username: str
    customer_name: str | None
    payment_method: str
    lines: dict[str, list] = field(default_factory=dict)  # product name (lower) -> [name, qty, price]


def _parse_time(raw: str, row_num: int) -> datetime:
    text = raw.strip().replace("Z", "+00:00")
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise SalesImportError(f"Row {row_num}: sold_at must be an ISO date-time (got {raw!r}).") from None
    value = value if value.tzinfo else value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def parse_sales_csv(content: bytes) -> list[_Receipt]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    rows = [row for row in csv.reader(io.StringIO(text)) if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        raise SalesImportError("The file needs a header row and at least one sale line.")
    if len(rows) - 1 > MAX_ROWS:
        raise SalesImportError(f"The file is limited to {MAX_ROWS:,} sale lines.")
    header = ["_".join(h.strip().lower().split()) for h in rows[0]]
    missing = [name for name in REQUIRED if name not in header]
    if missing:
        raise SalesImportError("Missing required column(s): " + ", ".join(missing) + ".")
    index = {name: header.index(name) for name in header}

    receipts: dict[str, _Receipt] = {}
    for row_num, row in enumerate(rows[1:], start=2):
        def cell(name, row=row):
            i = index.get(name)
            return row[i].strip() if i is not None and i < len(row) else ""

        key = cell("receipt_key")
        if not key:
            raise SalesImportError(f"Row {row_num}: receipt_key cannot be empty.")
        product_name = cell("product_name")
        if not product_name:
            raise SalesImportError(f"Row {row_num}: product_name cannot be empty.")
        try:
            quantity = int(cell("quantity"))
        except ValueError:
            raise SalesImportError(f"Row {row_num}: quantity must be a whole number.") from None
        if not 1 <= quantity <= 10_000:
            raise SalesImportError(f"Row {row_num}: quantity must be from 1 to 10,000.")
        price = None
        if cell("unit_price"):
            try:
                price = float(cell("unit_price").replace(",", ""))
            except ValueError:
                raise SalesImportError(f"Row {row_num}: unit_price must be a number.") from None
            if not 0 <= price <= 100_000_000:
                raise SalesImportError(f"Row {row_num}: unit_price must be between 0 and 100,000,000.")
        method = (cell("payment_method") or "cash").lower()
        if method not in ("cash", "card"):
            raise SalesImportError(f"Row {row_num}: payment_method must be cash or card.")
        customer = cell("customer_name") or None
        if customer and len(customer) > 200:
            raise SalesImportError(f"Row {row_num}: customer_name exceeds 200 characters.")

        receipt = receipts.get(key)
        if receipt is None:
            if len(receipts) >= MAX_RECEIPTS:
                raise SalesImportError(f"The file is limited to {MAX_RECEIPTS:,} receipts.")
            receipt = receipts[key] = _Receipt(
                key=key, sold_at=_parse_time(cell("sold_at"), row_num),
                cashier_username=cell("cashier_username"), customer_name=customer,
                payment_method=method,
            )
        line = receipt.lines.setdefault(product_name.lower(), [product_name, 0, price])
        line[1] += quantity
    return list(receipts.values())


def _naive_utc(value: datetime) -> datetime:
    # PostgreSQL returns aware datetimes and SQLite naive UTC ones; compare both as naive UTC.
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def import_sales(db_session, receipts: list[_Receipt], importing_user: User) -> dict:
    """Create the sales in one transaction. Returns counts for the summary."""
    products = {p.name.strip().lower(): p for p in db_session.execute(select(Product)).scalars().all()}
    unknown = sorted({line[0] for r in receipts for k, line in r.lines.items() if k not in products})
    if unknown:
        shown = ", ".join(unknown[:8]) + (f" and {len(unknown) - 8} more" if len(unknown) > 8 else "")
        raise SalesImportError(f"These products are not in your catalog: {shown}. "
                               "Import the matching catalog first, or fix the product names.")

    users = {u.username.lower(): u for u in db_session.execute(
        select(User).where(User.is_active.is_(True), User.role.in_(("owner", "cashier")))).scalars().all()}

    # Re-importing the same file would double every sale. Skip receipts whose
    # exact timestamp already exists, which real POS sales practically never share.
    times = [r.sold_at for r in receipts]
    existing = set()
    if times:
        existing = {_naive_utc(t) for t in db_session.execute(
            select(Sale.created_at).where(Sale.created_at >= min(times), Sale.created_at <= max(times))
        ).scalars().all()}

    created = skipped = lines = 0
    for receipt in receipts:
        if _naive_utc(receipt.sold_at) in existing:
            skipped += 1
            continue
        cashier = users.get(receipt.cashier_username.lower()) or importing_user
        items = []
        for key, (_, quantity, price) in receipt.lines.items():
            product = products[key]
            unit_price = product.sell_price if price is None else price
            items.append(SaleItem(product_id=product.id, quantity=quantity, unit_price=unit_price,
                                  unit_cost=product.cost_price or 0,
                                  subtotal=round(quantity * unit_price, 2)))
        db_session.add(Sale(
            cashier_id=cashier.id, payment_method=receipt.payment_method,
            customer_name=receipt.customer_name, created_at=receipt.sold_at,
            total_amount=round(sum(item.subtotal for item in items), 2), items=items,
        ))
        created += 1
        lines += len(items)
    db_session.commit()
    return {"receipts": created, "lines": lines, "skipped": skipped}
