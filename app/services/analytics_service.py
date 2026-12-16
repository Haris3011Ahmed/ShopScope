"""Store analytics computed in SQL.

Rules that the old page got wrong:
  * returns are subtracted from revenue and cost of goods (at the original sale price and cost)
  * inventory is valued at cost, not at selling price
  * days are grouped in the store's own time zone (set at signup or in Store settings), not UTC
"""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, func, select

from app.models import Category, Expense, Product, Return, ReturnItem, Sale, SaleItem

PERIODS = {"7": 7, "30": 30, "90": 90, "365": 365, "all": None}
TREND_DAYS_MAX = 30


def _period_start(days: int | None, tz: ZoneInfo, today: date) -> datetime | None:
    if days is None:
        return None
    first_day = today - timedelta(days=days - 1)
    return datetime.combine(first_day, time.min, tzinfo=tz).astimezone(UTC)


def _sold(db_session, start, group_cols):
    """Sold revenue and cost per group, for sales at or after `start`."""
    query = (select(*group_cols, func.coalesce(func.sum(SaleItem.subtotal), 0),
                    func.coalesce(func.sum(SaleItem.quantity * SaleItem.unit_cost), 0))
             .select_from(SaleItem).join(Sale, Sale.id == SaleItem.sale_id)
             .join(Product, Product.id == SaleItem.product_id)
             .outerjoin(Category, Category.id == Product.category_id))
    if start is not None:
        query = query.where(Sale.created_at >= start)
    if group_cols:
        query = query.group_by(*group_cols)
    return db_session.execute(query).all()


def _returned(db_session, start, group_cols):
    """Refunded value and cost per group, for returns processed at or after `start`."""
    query = (select(*group_cols,
                    func.coalesce(func.sum(ReturnItem.quantity * SaleItem.unit_price), 0),
                    func.coalesce(func.sum(ReturnItem.quantity * SaleItem.unit_cost), 0))
             .select_from(ReturnItem).join(Return, Return.id == ReturnItem.return_id)
             .join(SaleItem, and_(SaleItem.sale_id == Return.sale_id, SaleItem.product_id == ReturnItem.product_id))
             .join(Product, Product.id == ReturnItem.product_id)
             .outerjoin(Category, Category.id == Product.category_id))
    if start is not None:
        query = query.where(Return.created_at >= start)
    if group_cols:
        query = query.group_by(*group_cols)
    return db_session.execute(query).all()


def _net_by(db_session, start, group_cols):
    """{group key: [net revenue, net cost]}"""
    width = len(group_cols)
    totals: dict = {}
    for row in _sold(db_session, start, group_cols):
        key = tuple(row[:width])
        totals[key] = [float(row[width]), float(row[width + 1])]
    for row in _returned(db_session, start, group_cols):
        key = tuple(row[:width])
        entry = totals.setdefault(key, [0.0, 0.0])
        entry[0] -= float(row[width])
        entry[1] -= float(row[width + 1])
    return totals


def _margin(revenue, cost):
    return round((revenue - cost) / revenue * 100, 1) if revenue else 0.0


def store_analytics(db_session, period_key: str, tz_name: str, now: datetime | None = None) -> dict:
    tz = ZoneInfo(tz_name)
    now = (now or datetime.now(UTC)).astimezone(tz)
    if period_key not in PERIODS:
        period_key = "30"
    days = PERIODS[period_key]
    start = _period_start(days, tz, now.date())

    revenue, cogs = _net_by(db_session, start, []).get((), [0.0, 0.0])
    receipts = db_session.execute(
        select(func.count(Sale.id)).where(Sale.created_at >= start) if start is not None
        else select(func.count(Sale.id))).scalar_one()

    expense_query = select(func.coalesce(func.sum(Expense.amount), 0))
    if start is not None:
        expense_query = expense_query.where(Expense.date >= start.astimezone(tz).date())
    total_expenses = float(db_session.execute(expense_query).scalar_one())

    active = Product.is_active.is_(True)
    inventory_cost, inventory_retail, product_count, low_stock = db_session.execute(
        select(func.coalesce(func.sum(Product.stock_quantity * Product.cost_price), 0),
               func.coalesce(func.sum(Product.stock_quantity * Product.sell_price), 0),
               func.count(Product.id),
               func.coalesce(func.sum(case((Product.stock_quantity <= Product.min_threshold, 1), else_=0)), 0))
        .where(active)).one()

    categories = []
    for (name,), (rev, cost) in _net_by(db_session, start, [Category.name]).items():
        categories.append({"name": name or "Uncategorized", "revenue": round(rev, 2),
                           "gross_profit": round(rev - cost, 2), "margin": _margin(rev, cost)})
    categories.sort(key=lambda c: c["gross_profit"], reverse=True)

    products = []
    for (_, name, category), (rev, cost) in _net_by(db_session, start, [Product.id, Product.name, Category.name]).items():
        products.append({"name": name, "category": category or "Uncategorized", "revenue": round(rev, 2),
                         "gross_profit": round(rev - cost, 2), "margin": _margin(rev, cost)})
    products.sort(key=lambda p: p["gross_profit"], reverse=True)

    gross_profit = revenue - cogs
    return {
        "period": period_key,
        "revenue": round(revenue, 2), "cogs": round(cogs, 2), "gross_profit": round(gross_profit, 2),
        "margin": _margin(revenue, cogs), "total_expenses": round(total_expenses, 2),
        "net_profit": round(gross_profit - total_expenses, 2),
        "receipts": receipts, "average_basket": round(revenue / receipts, 2) if receipts else 0.0,
        "inventory_value": round(float(inventory_cost), 2), "inventory_retail": round(float(inventory_retail), 2),
        "product_count": product_count, "low_stock_count": int(low_stock),
        "categories": categories, "top_products": products[:8],
        "trend": daily_trend(db_session, tz, now, min(days or TREND_DAYS_MAX, TREND_DAYS_MAX)),
    }


def daily_trend(db_session, tz: ZoneInfo, now: datetime, days: int) -> list[tuple[str, float]]:
    """Net sales per local calendar day for the last `days` days, including days with no sales."""
    first_day = now.date() - timedelta(days=days - 1)
    start = datetime.combine(first_day, time.min, tzinfo=tz).astimezone(UTC)
    buckets = {first_day + timedelta(days=i): 0.0 for i in range(days)}
    for created_at, total in db_session.execute(
            select(Sale.created_at, Sale.total_amount).where(Sale.created_at >= start)):
        when = created_at if created_at.tzinfo else created_at.replace(tzinfo=UTC)
        day = when.astimezone(tz).date()
        if day in buckets:
            buckets[day] += float(total)
    returns = (select(Return.created_at, ReturnItem.quantity * SaleItem.unit_price)
               .select_from(ReturnItem).join(Return, Return.id == ReturnItem.return_id)
               .join(SaleItem, and_(SaleItem.sale_id == Return.sale_id, SaleItem.product_id == ReturnItem.product_id))
               .where(Return.created_at >= start))
    for created_at, value in db_session.execute(returns):
        when = created_at if created_at.tzinfo else created_at.replace(tzinfo=UTC)
        day = when.astimezone(tz).date()
        if day in buckets:
            buckets[day] -= float(value)
    return [(day.isoformat(), round(value, 2)) for day, value in sorted(buckets.items())]

