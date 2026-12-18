"""Stock control: adjustments, stock counts, movement history and reorder suggestions."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import ADJUSTMENT_REASONS, Product
from app.routes.helpers import acting_user, csv_response, guard, int_arg, lead_time_days
from app.services.analytics_service import AnalyticsError, run_engine
from app.services.inventory_service import list_categories, list_products
from app.services.partner_service import list_suppliers
from app.services.stock_service import AdjustmentError, InsufficientStockError, movement_history, record_adjustment
from app.services.store_service import store_timezone

stock_bp = Blueprint("stock", __name__)
ROLES = ("owner", "stock_keeper")
# Reasons a person can pick by hand ("opening" is written when a product is created).
MANUAL_REASONS = {key: label for key, label in ADJUSTMENT_REASONS.items() if key != "opening"}


def reorder_suggestions(db_session):
    """Products the engine says to reorder, with supplier and quantity, most urgent first."""
    data = run_engine(db_session, store_timezone(), "90", lead_time_days=lead_time_days())
    products = {p.id: p for p in list_products(db_session)}
    rows = []
    for pid, stats in data["products"].items():
        product = products.get(pid)
        if product is None:
            continue
        if stats["suggested_order"] > 0 or stats["status"] in ("out", "low"):
            quantity = stats["suggested_order"] or max(product.min_threshold * 2 - product.stock_quantity, 1)
            rows.append({"product": product, "stats": stats, "quantity": quantity,
                         "cost": round(quantity * float(product.cost_price or 0), 2)})
    rows.sort(key=lambda r: (r["stats"]["days_of_cover"] if r["stats"]["days_of_cover"] is not None else 1e9,
                             r["product"].name))
    return rows, data


@stock_bp.route("/stock", methods=["GET", "POST"])
def index():
    denied = guard(*ROLES)
    if denied:
        return denied
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("Stock changes need a signed-in staff account.", "error")
            return redirect(url_for("stock.index"))
        try:
            product_id = int_arg(request.form.get("product_id"))
            quantity = int_arg(request.form.get("quantity"))
            if product_id is None or quantity is None or quantity <= 0:
                raise AdjustmentError("Choose a product and a quantity above zero.")
            direction = request.form.get("direction")
            if direction not in ("add", "remove"):
                raise AdjustmentError("Choose whether stock goes up or down.")
            change = quantity if direction == "add" else -quantity
            reason = request.form.get("reason", "")
            if reason not in MANUAL_REASONS:
                raise AdjustmentError("Choose a reason for the adjustment.")
            adjustment = record_adjustment(db.session, user, product_id, change=change, reason=reason,
                                           note=request.form.get("note", "").strip() or None)
            product = db.session.get(Product, product_id)
            flash(f"{product.name}: {'+' if change > 0 else ''}{change}, now {adjustment.stock_after} in stock.", "success")
            return redirect(url_for("stock.index", product_id=product_id))
        except (AdjustmentError, InsufficientStockError) as exc:
            db.session.rollback()
            flash(str(exc), "error")
    try:
        suggestions, engine_data = reorder_suggestions(db.session)
    except AnalyticsError as exc:
        flash(f"Reorder suggestions are unavailable: {exc}", "error")
        suggestions, engine_data = [], None
    kind = request.args.get("kind", "")
    history = movement_history(db.session, limit=300)
    if kind:
        history = [m for m in history if m["kind"] == kind]
    if request.args.get("format") == "csv":
        return csv_response("stock-movements.csv", ["date", "product", "type", "change", "reference", "by", "detail"],
                            [[m["at"].isoformat(), m["product"], m["label"], m["change"], m["ref"] or "", m["user"],
                              m["detail"] or ""] for m in history])
    statuses = {}
    if engine_data:
        for stats in engine_data["products"].values():
            statuses[stats["status"]] = statuses.get(stats["status"], 0) + 1
    return render_template("pages/stock.html", products=list_products(db.session), reasons=MANUAL_REASONS,
                           selected=int_arg(request.args.get("product_id")), history=history[:150], kind=kind,
                           suggestions=suggestions, statuses=statuses, suppliers=list_suppliers(db.session),
                           lead_time=lead_time_days(), active_page="stock")


@stock_bp.route("/stock/count", methods=["GET", "POST"])
def count():
    """Stock take: type what is on the shelf; differences become 'Stock count' adjustments."""
    denied = guard(*ROLES)
    if denied:
        return denied
    category_id = int_arg(request.values.get("category_id"))
    products = list_products(db.session, category_id=category_id)
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("Stock counts need a signed-in staff account.", "error")
            return redirect(url_for("stock.count"))
        changed = 0
        try:
            for product in sorted(products, key=lambda p: p.id):
                raw = request.form.get(f"count_{product.id}", "").strip()
                if raw == "":
                    continue
                counted = int_arg(raw)
                if counted is None:
                    raise AdjustmentError(f"{product.name}: enter a whole number.")
                if record_adjustment(db.session, user, product.id, counted=counted, reason="count",
                                     note=request.form.get("note", "").strip() or None, commit=False):
                    changed += 1
            db.session.commit()
        except AdjustmentError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return render_template("pages/stock_count.html", products=products, categories=list_categories(db.session),
                                   category_id=category_id, form=request.form, active_page="stock")
        flash(f"Stock count saved. {changed} product{'' if changed == 1 else 's'} corrected; the rest matched."
              if changed else "Stock count saved. Every counted product matched the system.", "success")
        return redirect(url_for("stock.index", kind="adjustment"))
    return render_template("pages/stock_count.html", products=products, categories=list_categories(db.session),
                           category_id=category_id, form=None, active_page="stock")
