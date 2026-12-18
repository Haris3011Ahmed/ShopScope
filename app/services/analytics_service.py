"""Store analytics. Python fetches raw rows; the C++ engine's analytics module
does all the grouping, netting of returns, ranking, ABC classes and forecasts.

Rules kept from the earlier SQL version:
  * returns are subtracted from revenue and cost of goods (at what the customer paid and the original cost)
  * inventory is valued at cost, not at selling price
  * days are grouped in the store's own time zone, not UTC
Revenue excludes sales tax: tax is money collected for the government, not income.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, select

from app.models import (Category, Expense, Product, Purchase, Return, ReturnItem, Sale, SaleItem,
                        StockAdjustment, User)
from app.services import engine

PERIODS = {"7": 7, "30": 30, "90": 90, "365": 365, "all": None}
TREND_DAYS_MAX = 30
DEMAND_WINDOW_DAYS = 90  # must match the engine
WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
STATUS_LABELS = {"ok": "Healthy", "out": "Out of stock", "low": "Low stock", "reorder": "Reorder soon",
                 "dead": "Not selling", "overstock": "Overstocked"}
# DemandPattern in analytics_module.cpp -> how the forecast was made, in plain words.
FORECAST_METHODS = {0: "No sales in the last 90 days", 1: "Sells most days: weekday-adjusted smoothing",
                    2: "Sells now and then: Croston's method"}
PAYMENT_LABELS = {"cash": "Cash", "card": "Card", "mobile": "Mobile wallet", "bank": "Bank transfer"}


class AnalyticsError(RuntimeError):
    pass


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _local_seconds(value: datetime, tz: ZoneInfo) -> int:
    """The store's wall-clock time written as seconds since 1970 (see the engine's notes)."""
    local = _aware(value).astimezone(tz)
    return int(local.replace(tzinfo=UTC).timestamp())


def _day_number(day: date) -> int:
    return (day - date(1970, 1, 1)).days


def _clean(text: str | None) -> str:
    return (text or "").replace("\t", " ").replace("\n", " ").replace("\r", " ")


def _num(text: str) -> float:
    return float(text) if text not in ("", None) else 0.0


def _start_utc(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC)


def run_engine(db_session, tz_name: str, period_key: str = "30", now: datetime | None = None, *,
               focus_product_id: int | None = None, focus_days: int = 180, lead_time_days: int = 7,
               review_days: int = 14) -> dict:
    """Send the store's history to the analytics module and parse what comes back."""
    tz = ZoneInfo(tz_name)
    now = _aware(now or datetime.now(UTC)).astimezone(tz)
    today = now.date()
    if period_key not in PERIODS:
        period_key = "30"
    days = PERIODS[period_key]

    # Only fetch what the engine can use: the period, the period before it, the demand window
    # and the focus product's history.
    earliest_needed = today - timedelta(days=DEMAND_WINDOW_DAYS - 1)
    if days:
        earliest_needed = min(earliest_needed, today - timedelta(days=2 * days - 1))
    if focus_product_id:
        earliest_needed = min(earliest_needed, today - timedelta(days=focus_days - 1))
    since = None if days is None else _start_utc(earliest_needed, tz)

    lines = [f"config\t{_day_number(today)}\t{days or 0}\t{lead_time_days}\t{review_days}\t"
             f"{focus_product_id or 0}\t{focus_days}"]
    products = db_session.execute(
        select(Product.id, Product.stock_quantity, Product.cost_price, Product.sell_price, Product.min_threshold,
               Product.created_at, Category.name)
        .outerjoin(Category, Category.id == Product.category_id)
        .where(Product.is_active.is_(True)).order_by(Product.id)).all()
    for pid, stock, cost, price, threshold, created, category in products:
        created_day = _day_number(_aware(created).astimezone(tz).date()) if created else _day_number(today)
        lines.append(f"product\t{pid}\t{stock}\t{float(cost or 0):.4f}\t{float(price or 0):.4f}\t{threshold}\t"
                     f"{created_day}\t{_clean(category) or 'Uncategorized'}")

    sales = (select(Sale.created_at, Sale.id, SaleItem.product_id, SaleItem.quantity, SaleItem.subtotal,
                    SaleItem.tax_amount, SaleItem.unit_cost, Sale.payment_method, Sale.cashier_id,
                    SaleItem.discount_amount, Sale.customer_id)
             .join(Sale, Sale.id == SaleItem.sale_id).order_by(Sale.id, SaleItem.id))
    if since is not None:
        sales = sales.where(Sale.created_at >= since)
    for at, sale_id, pid, qty, subtotal, tax, unit_cost, payment, cashier, discount, customer in db_session.execute(sales):
        revenue = float(subtotal) - float(tax or 0)
        lines.append(f"sale\t{_local_seconds(at, tz)}\t{sale_id}\t{pid}\t{qty}\t{revenue:.4f}\t"
                     f"{qty * float(unit_cost or 0):.4f}\t{_clean(payment)}\t{cashier}\t{float(discount or 0):.4f}\t"
                     f"{customer or 0}")

    returns = (select(Return.created_at, ReturnItem.product_id, ReturnItem.quantity, SaleItem.quantity,
                      SaleItem.subtotal, SaleItem.tax_amount, SaleItem.unit_cost)
               .select_from(ReturnItem).join(Return, Return.id == ReturnItem.return_id)
               .join(SaleItem, and_(SaleItem.sale_id == Return.sale_id, SaleItem.product_id == ReturnItem.product_id)))
    if since is not None:
        returns = returns.where(Return.created_at >= since)
    for at, pid, qty, sold_qty, subtotal, tax, unit_cost in db_session.execute(returns):
        revenue = qty * (float(subtotal) - float(tax or 0)) / sold_qty if sold_qty else 0.0
        lines.append(f"return\t{_local_seconds(at, tz)}\t{pid}\t{qty}\t{revenue:.4f}\t{qty * float(unit_cost or 0):.4f}")

    if focus_product_id:
        for at, qty in db_session.execute(select(Purchase.created_at, Purchase.quantity)
                                          .where(Purchase.product_id == focus_product_id)):
            lines.append(f"receive\t{_local_seconds(at, tz)}\t{focus_product_id}\t{qty}")
        for at, qty in db_session.execute(select(StockAdjustment.created_at, StockAdjustment.quantity)
                                          .where(StockAdjustment.product_id == focus_product_id)):
            lines.append(f"adjust\t{_local_seconds(at, tz)}\t{focus_product_id}\t{qty}")

    expenses = select(Expense.date, Expense.amount, Expense.category)
    if days:
        expenses = expenses.where(Expense.date >= today - timedelta(days=days - 1))
    for day, amount, category in db_session.execute(expenses):
        lines.append(f"expense\t{_day_number(day)}\t{float(amount):.2f}\t{_clean(category)}")

    try:
        result = engine.run("analytics", input_name="history.tsv",
                            input_bytes=("\n".join(lines) + "\n").encode("utf-8"))
    except engine.EngineUnavailableError as exc:
        raise AnalyticsError(str(exc)) from None
    if result.code != engine.EXIT_OK:
        raise AnalyticsError("; ".join(result.errors))
    return _parse(result.output, period_key)


def _parse(text: str, period_key: str) -> dict:
    data: dict = {"period": period_key, "summary": {}, "days": [], "weeks": [], "months": [], "products": {},
                  "payment": [], "cashier": [], "customer": [], "category": [], "expenses_by_category": [],
                  "heat": [], "basket": [], "pday": [], "pforecast": [], "pheat": [], "pweekday": [], "pstat": {}}
    for fields in engine.tsv_rows(text):
        kind = fields[0]
        if kind == "summary":
            data["summary"][fields[1]] = fields[2]
        elif kind == "day":
            _, day, revenue, profit, receipts, units, returns, ma7 = fields
            data["days"].append({"date": day, "revenue": _num(revenue), "profit": _num(profit),
                                 "receipts": int(receipts), "units": int(units), "returns": _num(returns),
                                 "ma7": _num(ma7)})
        elif kind == "week":
            _, start, revenue, profit, receipts, units = fields
            data["weeks"].append({"start": start, "revenue": _num(revenue), "profit": _num(profit),
                                  "receipts": int(receipts), "units": int(units)})
        elif kind == "month":
            _, month, revenue, profit, expenses, receipts = fields
            data["months"].append({"month": month, "revenue": _num(revenue), "profit": _num(profit),
                                   "expenses": _num(expenses), "net": round(_num(profit) - _num(expenses), 2),
                                   "receipts": int(receipts)})
        elif kind in ("payment", "cashier", "customer", "category"):
            _, key, receipts, revenue, profit, units = fields
            data[kind].append({"key": key, "receipts": int(receipts), "revenue": _num(revenue),
                               "profit": _num(profit), "units": int(units)})
        elif kind == "expense":
            data["expenses_by_category"].append({"category": fields[1], "amount": _num(fields[2])})
        elif kind == "heat":
            data["heat"].append({"weekday": int(fields[1]), "hour": int(fields[2]), "revenue": _num(fields[3]),
                                 "receipts": int(fields[4])})
        elif kind == "basket":
            data["basket"].append({"from": _num(fields[1]), "to": _num(fields[2]) if fields[2] else None,
                                   "count": int(fields[3])})
        elif kind == "product":
            (_, pid, units, revenue, profit, margin, returned, abc, daily, forecast_30, cover, reorder_point,
             suggested, sell_through, idle, status) = fields
            data["products"][int(pid)] = {
                "units": int(units), "revenue": _num(revenue), "profit": _num(profit), "margin": _num(margin),
                "returned": int(returned), "abc": abc, "daily_demand": _num(daily), "forecast_30": _num(forecast_30),
                "days_of_cover": _num(cover) if cover else None, "reorder_point": int(reorder_point),
                "suggested_order": int(suggested), "sell_through": _num(sell_through),
                "days_since_sale": int(idle) if idle else None, "status": status,
                "status_label": STATUS_LABELS.get(status, status)}
        elif kind == "pday":
            _, day, units, revenue, profit, stock, received, returned = fields
            data["pday"].append({"date": day, "units": int(units), "revenue": _num(revenue), "profit": _num(profit),
                                 "stock": int(stock), "received": int(received), "returned": int(returned)})
        elif kind == "pforecast":
            data["pforecast"].append({"date": fields[1], "units": _num(fields[2]), "stock": int(fields[3])})
        elif kind == "pheat":
            data["pheat"].append({"weekday": int(fields[1]), "hour": int(fields[2]), "units": int(fields[3])})
        elif kind == "pweekday":
            data["pweekday"].append({"weekday": int(fields[1]), "factor": _num(fields[2])})
        elif kind == "pstat":
            data["pstat"][fields[1]] = _num(fields[2])
    return data


def _margin(revenue, profit):
    return round(profit / revenue * 100, 1) if revenue else 0.0


def _change(now_value: float, before: float | None):
    """Percentage change against the previous period, or None when there is nothing to compare."""
    if before is None or before == 0:
        return None
    return round((now_value - before) / abs(before) * 100, 1)


def store_analytics(db_session, period_key: str, tz_name: str, now: datetime | None = None,
                    lead_time_days: int = 7) -> dict:
    """Everything the Analytics page (and the AI assistant) shows for one period."""
    data = run_engine(db_session, tz_name, period_key, now, lead_time_days=lead_time_days)
    s = data["summary"]
    revenue, cogs = _num(s.get("revenue")), _num(s.get("cogs"))
    gross_profit = _num(s.get("gross_profit"))
    receipts = int(s.get("receipts", 0))

    names = {pid: (name, category or "Uncategorized", sku, unit, stock, has_image)
             for pid, name, category, sku, unit, stock, has_image in db_session.execute(
                 select(Product.id, Product.name, Category.name, Product.sku, Product.unit, Product.stock_quantity,
                        Product.image_path)
                 .outerjoin(Category, Category.id == Product.category_id))}
    product_rows = []
    for pid, stats in data["products"].items():
        name, category, sku, unit, stock, image = names.get(pid, (f"Product #{pid}", "Uncategorized", None, "pcs", 0, None))
        product_rows.append({"id": pid, "name": name, "category": category, "sku": sku, "unit": unit, "stock": stock,
                             "image": image, **stats, "gross_profit": stats["profit"]})
    by_profit = sorted((p for p in product_rows if p["units"] or p["revenue"]),
                       key=lambda p: p["gross_profit"], reverse=True)

    categories = [{"name": c["key"], "revenue": round(c["revenue"], 2), "gross_profit": round(c["profit"], 2),
                   "margin": _margin(c["revenue"], c["profit"]), "units": c["units"]} for c in data["category"]]
    categories.sort(key=lambda c: c["gross_profit"], reverse=True)

    cashier_names = dict(db_session.execute(select(User.id, User.full_name)).all())
    cashiers = [{"name": cashier_names.get(int(c["key"]), f"Staff #{c['key']}"), "receipts": c["receipts"],
                 "revenue": c["revenue"], "average": round(c["revenue"] / c["receipts"], 2) if c["receipts"] else 0}
                for c in data["cashier"]]
    cashiers.sort(key=lambda c: c["revenue"], reverse=True)
    payments = [{"method": PAYMENT_LABELS.get(p["key"], p["key"].title()), "receipts": p["receipts"],
                 "revenue": p["revenue"]} for p in data["payment"]]
    payments.sort(key=lambda p: p["revenue"], reverse=True)

    abc = {"A": [0, 0.0], "B": [0, 0.0], "C": [0, 0.0]}
    for p in product_rows:
        abc[p["abc"]][0] += 1
        abc[p["abc"]][1] += p["revenue"]
    status_counts: dict[str, int] = {}
    for p in product_rows:
        status_counts[p["status"]] = status_counts.get(p["status"], 0) + 1

    has_previous = "prev_revenue" in s
    prev_revenue = _num(s.get("prev_revenue")) if has_previous else None
    prev_profit = _num(s.get("prev_gross_profit")) if has_previous else None
    prev_receipts = int(s.get("prev_receipts", 0)) if has_previous else None
    trend_days = data["days"][-TREND_DAYS_MAX:]

    return {
        "period": data["period"],
        "revenue": round(revenue, 2), "cogs": round(cogs, 2), "gross_profit": round(gross_profit, 2),
        "margin": _num(s.get("margin")), "total_expenses": _num(s.get("expenses")),
        "net_profit": _num(s.get("net_profit")),
        "receipts": receipts, "average_basket": _num(s.get("average_basket")),
        "items_per_basket": _num(s.get("items_per_basket")), "units": int(s.get("units", 0)),
        "returns_value": _num(s.get("returns_value")), "return_rate": _num(s.get("return_rate")),
        "discounts": _num(s.get("discounts")),
        "inventory_value": _num(s.get("inventory_cost")), "inventory_retail": _num(s.get("inventory_retail")),
        "product_count": int(s.get("product_count", 0)), "low_stock_count": int(s.get("low_stock_count", 0)),
        "out_of_stock_count": int(s.get("out_of_stock_count", 0)),
        "dead_stock_count": int(s.get("dead_stock_count", 0)), "dead_stock_value": _num(s.get("dead_stock_value")),
        "reorder_count": int(s.get("reorder_count", 0)),
        "turnover": _num(s.get("turnover")), "gmroi": _num(s.get("gmroi")),
        "first_day": s.get("first_day"), "last_day": s.get("last_day"), "period_days": int(s.get("period_days", 0)),
        "changes": {"revenue": _change(revenue, prev_revenue), "gross_profit": _change(gross_profit, prev_profit),
                    "receipts": _change(receipts, prev_receipts)},
        "categories": categories, "top_products": by_profit[:8], "worst_products": [
            p for p in sorted(product_rows, key=lambda p: p["gross_profit"]) if p["revenue"] or p["units"]][:5],
        "products": product_rows,
        "trend": [(d["date"], d["revenue"]) for d in trend_days],
        "days": data["days"], "weeks": data["weeks"], "months": data["months"],
        "payments": payments, "cashiers": cashiers, "heat": data["heat"], "basket": data["basket"],
        "expenses_by_category": sorted(data["expenses_by_category"], key=lambda e: e["amount"], reverse=True),
        "abc": abc, "status_counts": status_counts, "customers": data["customer"],
    }


def product_analytics(db_session, product: Product, tz_name: str, *, days: int = 180, lead_time_days: int = 7,
                      now: datetime | None = None) -> dict:
    """One product over time: sales, profit, stock level, forecast and reorder advice."""
    data = run_engine(db_session, tz_name, "90", now, focus_product_id=product.id, focus_days=days,
                      lead_time_days=lead_time_days)
    stats = data["products"].get(product.id)
    history = data["pday"]
    totals = {"units": sum(d["units"] for d in history), "revenue": round(sum(d["revenue"] for d in history), 2),
              "profit": round(sum(d["profit"] for d in history), 2),
              "received": sum(d["received"] for d in history), "returned": sum(d["returned"] for d in history)}
    totals["margin"] = _margin(totals["revenue"], totals["profit"])
    selling_days = sum(1 for d in history if d["units"])
    weekday_units = [0] * 7
    for d in history:
        weekday_units[date.fromisoformat(d["date"]).weekday()] += d["units"]
    return {"stats": stats, "history": history, "forecast": data["pforecast"], "heat": data["pheat"],
            "weekday_units": weekday_units, "totals": totals, "selling_days": selling_days, "days": days,
            "sigma": data["pstat"].get("sigma", 0.0),
            "method": FORECAST_METHODS.get(int(data["pstat"].get("pattern", 0)), FORECAST_METHODS[0])}


def customer_totals(db_session, tz_name: str) -> dict[int, dict]:
    """Receipts and spend per customer over all time, keyed by customer id."""
    data = run_engine(db_session, tz_name, "all")
    return {int(c["key"]): c for c in data["customer"]}
