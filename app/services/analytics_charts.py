"""Chart configurations for the Analytics page.

The numbers come from the C++ analytics module (see analytics_service.store_analytics);
this file only reshapes them into the JSON that static/js/charts.js draws. Keeping the
shaping here keeps the template readable.
"""
from __future__ import annotations

from datetime import date

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
HOURS = [f"{h:02d}" for h in range(24)]
ABC_NAMES = {"A": "A: top 80% of sales", "B": "B: next 15%", "C": "C: last 5%"}
STATUS_ORDER = [("out", "Out of stock"), ("low", "Low stock"), ("reorder", "Reorder soon"),
                ("dead", "Not selling"), ("overstock", "Overstocked"), ("ok", "Healthy")]


def _short_day(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%d %b")
    except ValueError:
        return iso


def _month_name(key: str) -> str:
    try:
        return date.fromisoformat(key + "-01").strftime("%b %Y")
    except ValueError:
        return key


def build(stats: dict, customer_names: dict[int, str]) -> dict:
    days = stats["days"]
    # Long periods read better by week than as hundreds of daily points.
    by_week = len(days) > 120
    if by_week:
        buckets = stats["weeks"]
        labels = [f"Week of {_short_day(w['start'])}" for w in buckets]
        short = [_short_day(w["start"]) for w in buckets]
        sales_series = [{"name": "Net sales", "values": [w["revenue"] for w in buckets], "area": True},
                        {"name": "Gross profit", "values": [w["profit"] for w in buckets], "colour": 2}]
        receipts = [w["receipts"] for w in buckets]
        units = [w["units"] for w in buckets]
    else:
        labels = [d["date"] for d in days]
        short = [_short_day(d["date"]) for d in days]
        sales_series = [{"name": "Net sales", "values": [d["revenue"] for d in days], "area": True},
                        {"name": "7-day average", "values": [d["ma7"] for d in days], "dashed": True, "colour": 1},
                        {"name": "Gross profit", "values": [d["profit"] for d in days], "colour": 2}]
        receipts = [d["receipts"] for d in days]
        units = [d["units"] for d in days]
    bucket_name = "Week" if by_week else "Date"

    heat = [[0.0] * 24 for _ in WEEKDAYS]
    for cell in stats["heat"]:
        if 0 <= cell["weekday"] < 7 and 0 <= cell["hour"] < 24:
            heat[cell["weekday"]][cell["hour"]] = cell["revenue"]
    weekday_totals = [round(sum(row), 2) for row in heat]
    hour_totals = [round(sum(heat[d][h] for d in range(7)), 2) for h in range(24)]

    months = stats["months"]
    basket = stats["basket"]
    basket_labels = [(f"{b['from']:,.0f}+" if b["to"] is None else f"{b['from']:,.0f}–{b['to']:,.0f}") for b in basket]

    customers = sorted(stats["customers"], key=lambda c: c["revenue"], reverse=True)[:8]
    top = stats["top_products"]
    by_units = sorted((p for p in stats["products"] if p["units"]), key=lambda p: p["units"], reverse=True)[:8]
    categories = stats["categories"]
    category_by_sales = sorted(categories, key=lambda c: c["revenue"], reverse=True)

    status_counts = stats["status_counts"]
    return {
        "sales": {"type": "line", "labels": labels, "short_labels": short, "series": sales_series, "money": True,
                  "x_name": bucket_name, "label": "Net sales and gross profit over time"},
        "receipts": {"type": "bar", "labels": labels, "short_labels": short, "x_name": bucket_name,
                     "series": [{"name": "Receipts", "values": receipts}], "label": "Receipts over time"},
        "units": {"type": "bar", "labels": labels, "short_labels": short, "x_name": bucket_name,
                  "series": [{"name": "Units sold", "values": units, "colour": 2}], "label": "Units sold over time"},
        "months": {"type": "bar", "labels": [_month_name(m["month"]) for m in months],
                   "short_labels": [_month_name(m["month"])[:3] for m in months], "x_name": "Month", "money": True,
                   "series": [{"name": "Gross profit", "values": [m["profit"] for m in months]},
                              {"name": "Expenses", "values": [m["expenses"] for m in months], "colour": 1}],
                   "label": "Gross profit and expenses by month"},
        "net_months": {"type": "bar", "labels": [_month_name(m["month"]) for m in months],
                       "short_labels": [_month_name(m["month"])[:3] for m in months], "x_name": "Month", "money": True,
                       "series": [{"name": "Net profit", "values": [m["net"] for m in months], "colour": 2}],
                       "label": "Net profit by month"},
        "heat": {"type": "heatmap", "rows": WEEKDAYS, "cols": HOURS, "values": heat, "money": True,
                 "label": "Net sales by weekday and hour"},
        "weekdays": {"type": "bar", "labels": WEEKDAYS, "x_name": "Weekday", "money": True,
                     "series": [{"name": "Net sales", "values": weekday_totals}], "label": "Net sales by weekday"},
        "hours": {"type": "bar", "labels": [f"{h}:00" for h in HOURS], "short_labels": HOURS, "x_name": "Hour",
                  "money": True, "series": [{"name": "Net sales", "values": hour_totals}], "label": "Net sales by hour"},
        "payments": {"type": "hbar", "labels": [p["method"] for p in stats["payments"]],
                     "values": [p["revenue"] for p in stats["payments"]], "money": True,
                     "total": sum(p["revenue"] for p in stats["payments"]) or None,
                     "note": [f"{p['receipts']} receipts" for p in stats["payments"]],
                     "x_name": "Payment method", "value_name": "Net sales", "label": "Sales by payment method"},
        "cashiers": {"type": "hbar", "labels": [c["name"] for c in stats["cashiers"]],
                     "values": [c["revenue"] for c in stats["cashiers"]], "money": True, "colour": 6,
                     "note": [f"{c['receipts']} receipts · avg {c['average']:,.2f}" for c in stats["cashiers"]],
                     "x_name": "Staff member", "value_name": "Net sales", "label": "Sales by staff member"},
        "category_profit": {"type": "hbar", "labels": [c["name"] for c in categories],
                            "values": [c["gross_profit"] for c in categories], "money": True, "colour": 2,
                            "note": [f"{c['margin']}% margin · {c['units']} units" for c in categories],
                            "x_name": "Category", "value_name": "Gross profit", "label": "Gross profit by category"},
        "category_sales": {"type": "hbar", "labels": [c["name"] for c in category_by_sales],
                           "values": [c["revenue"] for c in category_by_sales], "money": True,
                           "total": sum(c["revenue"] for c in category_by_sales) or None,
                           "x_name": "Category", "value_name": "Net sales", "label": "Share of sales by category"},
        "basket": {"type": "bar", "labels": basket_labels, "x_name": "Receipt value",
                   "series": [{"name": "Receipts", "values": [b["count"] for b in basket], "colour": 3}],
                   "label": "How many receipts fall in each value band"},
        "expenses": {"type": "hbar", "labels": [e["category"] for e in stats["expenses_by_category"]],
                     "values": [e["amount"] for e in stats["expenses_by_category"]], "money": True, "colour": 1,
                     "total": sum(e["amount"] for e in stats["expenses_by_category"]) or None,
                     "x_name": "Expense category", "value_name": "Amount", "label": "Expenses by category"},
        "abc": {"type": "hbar", "labels": [ABC_NAMES[k] for k in "ABC"],
                "values": [round(stats["abc"][k][1], 2) for k in "ABC"], "money": True,
                "total": sum(stats["abc"][k][1] for k in "ABC") or None,
                "note": [f"{stats['abc'][k][0]} products" for k in "ABC"],
                "x_name": "Class", "value_name": "Net sales", "label": "ABC analysis of products"},
        "status": {"type": "hbar", "labels": [label for _, label in STATUS_ORDER],
                   "values": [status_counts.get(key, 0) for key, _ in STATUS_ORDER], "colour": 6,
                   "x_name": "Stock status", "value_name": "Products", "label": "Products by stock status"},
        "top_profit": {"type": "hbar", "labels": [p["name"] for p in top], "values": [p["gross_profit"] for p in top],
                       "money": True, "colour": 2, "note": [f"{p['margin']}% margin" for p in top],
                       "x_name": "Product", "value_name": "Gross profit", "label": "Most profitable products"},
        "top_units": {"type": "hbar", "labels": [p["name"] for p in by_units], "values": [p["units"] for p in by_units],
                      "note": [p["unit"] for p in by_units], "x_name": "Product", "value_name": "Units sold",
                      "label": "Best sellers by units"},
        "customers": {"type": "hbar", "labels": [customer_names.get(int(c["key"]), f"Customer #{c['key']}") for c in customers],
                      "values": [c["revenue"] for c in customers], "money": True, "colour": 4,
                      "note": [f"{c['receipts']} visits" for c in customers],
                      "x_name": "Customer", "value_name": "Net sales", "label": "Top customers"},
    }
