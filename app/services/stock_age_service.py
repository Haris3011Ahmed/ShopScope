"""Feeds stock history to the C++ engine's costing module and stores its results.

Runs from the nightly cron route, the `flask engine-run` command, or the owner's
"Recalculate" button. Pages only read the stored ProductMetric rows.
"""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import ProgrammingError

from app.models import Product, ProductMetric, Purchase, Return, ReturnItem, Sale, SaleItem
from app.services import engine

# Order of movements that share a timestamp: stock arrives before it is sold.
_TYPE_ORDER = {"R": 0, "T": 1, "S": 2}


def _epoch(value: datetime | None) -> int:
    if value is None:
        return 0
    if value.tzinfo is None:  # SQLite hands back naive UTC
        value = value.replace(tzinfo=UTC)
    return int(value.timestamp())


def build_costing_input(db_session, as_of: datetime) -> bytes:
    moves: dict[int, list[tuple[int, str, int, float]]] = {}
    for product_id, at, qty, cost in db_session.execute(
            select(Purchase.product_id, Purchase.created_at, Purchase.quantity, Purchase.unit_cost)):
        moves.setdefault(product_id, []).append((_epoch(at), "R", qty, cost or 0))
    for product_id, at, qty in db_session.execute(
            select(SaleItem.product_id, Sale.created_at, SaleItem.quantity).join(Sale, Sale.id == SaleItem.sale_id)):
        moves.setdefault(product_id, []).append((_epoch(at), "S", qty, 0))
    for product_id, at, qty in db_session.execute(
            select(ReturnItem.product_id, Return.created_at, ReturnItem.quantity)
            .join(Return, Return.id == ReturnItem.return_id)):
        moves.setdefault(product_id, []).append((_epoch(at), "T", qty, 0))

    lines = [f"asof\t{_epoch(as_of)}"]
    products = db_session.execute(
        select(Product.id, Product.stock_quantity, Product.cost_price, Product.created_at).order_by(Product.id))
    for product_id, stock, cost, created in products:
        lines.append(f"product\t{product_id}\t{stock}\t{float(cost or 0):.4f}\t{_epoch(created)}")
        for at, kind, qty, unit_cost in sorted(moves.get(product_id, []), key=lambda m: (m[0], _TYPE_ORDER[m[1]])):
            lines.append(f"move\t{at}\t{kind}\t{qty}\t{float(unit_cost):.4f}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def run_costing(db_session, as_of: datetime | None = None) -> int:
    """Replace the current store's ProductMetric rows with a fresh engine run. Returns the product count.

    Every query here is limited to the current store (app/tenancy.py), so the engine
    only ever sees one store's movements.
    """
    as_of = as_of or datetime.now(UTC)
    result = engine.run("costing", input_name="movements.tsv",
                        input_bytes=build_costing_input(db_session, as_of), with_errors=False)
    if result.code != engine.EXIT_OK:
        raise engine.EngineUnavailableError("; ".join(result.errors))
    rows = []
    for fields in engine.tsv_rows(result.output):
        (pid, opening, avg, fifo_value, fifo_unit, fifo_cogs, avg_age, oldest,
         b30, b60, b90, b90plus, flag) = fields
        rows.append(ProductMetric(
            product_id=int(pid), opening_qty=int(opening), avg_cost=float(avg), fifo_value=float(fifo_value),
            fifo_unit_cost=float(fifo_unit), fifo_cogs=float(fifo_cogs), avg_age_days=float(avg_age),
            oldest_age_days=int(oldest), qty_0_30=int(b30), qty_31_60=int(b60), qty_61_90=int(b90),
            qty_90_plus=int(b90plus), flag=flag, computed_at=as_of,
        ))
    db_session.execute(delete(ProductMetric))
    db_session.add_all(rows)
    db_session.commit()
    return len(rows)


def oldest_stock(db_session, limit: int = 8):
    """Products with the most money tied up in stock older than 90 days."""
    try:
        rows = db_session.execute(
            select(Product.name, ProductMetric)
            .join(ProductMetric, ProductMetric.product_id == Product.id)
            .where(Product.is_active.is_(True), ProductMetric.qty_90_plus > 0)
        ).all()
    except ProgrammingError:
        # The product_metrics table arrives with migration c7d2e4f6a8b1; until it has run,
        # show the page without the stock-age panel instead of failing.
        db_session.rollback()
        return [], None
    items = [{"name": name, "qty": m.qty_90_plus, "value": round(m.qty_90_plus * (m.fifo_unit_cost or 0), 2),
              "avg_age": m.avg_age_days, "oldest": m.oldest_age_days} for name, m in rows]
    items.sort(key=lambda item: item["value"], reverse=True)
    computed = db_session.execute(select(ProductMetric.computed_at).limit(1)).scalar_one_or_none()
    return items[:limit], computed


def run_costing_all_stores(db_session, as_of: datetime | None = None) -> dict[str, int]:
    """Run the costing module once per store. Returns {store code: product count}."""
    from app.models import Business
    from app.tenancy import tenant_scope

    as_of = as_of or datetime.now(UTC)
    stores = db_session.execute(select(Business.id, Business.code).order_by(Business.id)).all()
    results = {}
    for store_id, code in stores:
        with tenant_scope(store_id):
            results[code] = run_costing(db_session, as_of)
    return results
