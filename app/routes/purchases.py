"""Purchase receiving and purchase orders. Attribution: Yousaf's procurement workflow.
Stock and average-cost mutations use the shared transaction services.
"""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import select

from app.extensions import db
from app.models import Product, PurchaseOrder
from app.routes.helpers import acting_user, csv_response, date_arg, guard, int_arg
from app.services.partner_service import list_suppliers
from app.services.purchase_service import (
    InactiveProductError,
    InvalidQuantityError,
    PurchaseOrderError,
    cancel_order,
    close_order,
    create_order,
    list_orders,
    list_purchases,
    place_order,
    receive_order,
    record_purchase,
)
from app.services.stock_service import ProductNotFoundError

purchases_bp = Blueprint("purchases", __name__)
ROLES = ("owner", "stock_keeper")
STATUS_LABELS = {"draft": "Draft", "ordered": "Ordered", "partial": "Partly received", "received": "Received",
                 "cancelled": "Cancelled"}


def _active_products():
    return list(db.session.execute(select(Product).where(Product.is_active.is_(True)).order_by(Product.name)).scalars())


@purchases_bp.route("/purchases", methods=["GET", "POST"])
def index():
    denied = guard(*ROLES)
    if denied:
        return denied
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("Purchase receiving requires a signed-in staff account. Demo sessions cannot write transactions.", "error")
            return redirect(url_for("purchases.index"))
        try:
            product_id = int(request.form.get("product_id", ""))
            quantity = int(request.form.get("quantity", ""))
            unit_cost = float(request.form.get("unit_cost", ""))
            if not 0 <= unit_cost <= 100_000_000:
                raise ValueError("Unit cost must be between 0 and 100,000,000.")
            supplier_id = int_arg(request.form.get("supplier_id"))
            supplier = request.form.get("supplier", "").strip() or None
            note = request.form.get("note", "").strip() or None
            if supplier and len(supplier) > 200:
                raise ValueError("Supplier name must be 200 characters or fewer.")
            if note and len(note) > 2000:
                raise ValueError("Purchase note must be 2,000 characters or fewer.")
            _, product = record_purchase(db.session, user, {
                "product_id": product_id, "quantity": quantity, "unit_cost": unit_cost,
                "supplier": supplier, "supplier_id": supplier_id, "note": note,
            })
            flash(f"Received {quantity} × {product.name}. Stock is now {product.stock_quantity}; average cost "
                  f"{product.cost_price:,.2f}.", "success")
            return redirect(url_for("purchases.index"))
        except InvalidQuantityError:
            db.session.rollback()
            flash("Quantity must be a whole number from 1 to 1,000,000.", "error")
        except ProductNotFoundError:
            db.session.rollback()
            flash("Product not found.", "error")
        except InactiveProductError:
            db.session.rollback()
            flash("That product is archived and cannot receive stock.", "error")
        except (ValueError, TypeError):
            db.session.rollback()
            flash("Enter a valid product, quantity and unit cost.", "error")

    purchases = list_purchases(db.session, limit=200)
    if request.args.get("format") == "csv":
        names = dict(db.session.execute(select(Product.id, Product.name)).all())
        return csv_response("purchases.csv", ["date", "product", "quantity", "unit_cost", "total", "supplier", "order", "note"],
                            [[p.created_at.isoformat(), names.get(p.product_id, ""), p.quantity, float(p.unit_cost),
                              round(p.quantity * float(p.unit_cost), 2), p.supplier or "", p.order_id or "", p.note or ""]
                             for p in purchases])
    product_map = {p.id: p for p in db.session.execute(
        select(Product).where(Product.id.in_({p.product_id for p in purchases}))).scalars()} if purchases else {}
    orders = list_orders(db.session)
    open_orders = [o for o in orders if o.status in ("draft", "ordered", "partial")]
    return render_template("pages/purchases.html", products=_active_products(), purchases=purchases,
                           product_map=product_map, suppliers=list_suppliers(db.session), open_orders=open_orders,
                           closed_orders=[o for o in orders if o not in open_orders][:20], status_labels=STATUS_LABELS,
                           active_page="purchases")


@purchases_bp.route("/purchases/orders/new", methods=["GET", "POST"])
def new_order():
    denied = guard(*ROLES)
    if denied:
        return denied
    products = _active_products()
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("Purchase orders need a signed-in staff account.", "error")
            return redirect(url_for("purchases.index"))
        lines = []
        for product_id, quantity, cost in zip(request.form.getlist("line_product"), request.form.getlist("line_qty"),
                                              request.form.getlist("line_cost")):
            if not product_id:
                continue
            if int_arg(product_id) is None or int_arg(quantity) is None:
                flash("Each line needs a product and a whole-number quantity.", "error")
                break
            try:
                lines.append((int(product_id), int(quantity), float(cost or 0)))
            except ValueError:
                flash("Unit costs must be numbers.", "error")
                break
        else:
            try:
                order = create_order(db.session, user, int_arg(request.form.get("supplier_id")), lines,
                                     expected=date_arg(request.form.get("expected_date")),
                                     note=request.form.get("note", "").strip()[:2000] or None,
                                     place=request.form.get("action") == "place")
                flash(f"Purchase order #{order.id} {'placed' if order.status == 'ordered' else 'saved as a draft'}.",
                      "success")
                return redirect(url_for("purchases.order_detail", order_id=order.id))
            except PurchaseOrderError as exc:
                db.session.rollback()
                flash(str(exc), "error")
    # Prefill from reorder suggestions or a product page: ?product_id=1&qty_1=10 or ?product_id=1&qty=10
    prefill = []
    by_id = {p.id: p for p in products}
    for raw in request.args.getlist("product_id"):
        pid = int_arg(raw)
        if pid in by_id:
            qty = int_arg(request.args.get(f"qty_{pid}")) or int_arg(request.args.get("qty")) or 1
            prefill.append({"product": by_id[pid], "qty": max(qty, 1), "cost": float(by_id[pid].cost_price or 0)})
    supplier_guess = None
    if prefill and len({line["product"].supplier_id for line in prefill}) == 1:
        supplier_guess = prefill[0]["product"].supplier_id
    return render_template("pages/purchase_order_form.html", products=products, suppliers=list_suppliers(db.session),
                           prefill=prefill, supplier_guess=supplier_guess, active_page="purchases")


@purchases_bp.route("/purchases/orders/<int:order_id>", methods=["GET", "POST"])
def order_detail(order_id):
    denied = guard(*ROLES)
    if denied:
        return denied
    order = db.session.get(PurchaseOrder, order_id)
    if order is None:
        flash("Purchase order not found.", "error")
        return redirect(url_for("purchases.index"))
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("Purchase orders need a signed-in staff account.", "error")
            return redirect(url_for("purchases.order_detail", order_id=order_id))
        action = request.form.get("action")
        try:
            if action == "place":
                place_order(db.session, order)
                flash("Order placed. Receive it here when the delivery arrives.", "success")
            elif action == "cancel":
                cancel_order(db.session, order)
                flash("Order cancelled.", "success")
            elif action == "close":
                close_order(db.session, order)
                flash("Order closed. The missing units are no longer expected.", "success")
            elif action == "receive":
                received, costs = {}, {}
                for line in order.items:
                    qty = int_arg(request.form.get(f"receive_{line.id}", "0") or "0")
                    if qty is None:
                        raise PurchaseOrderError("Enter whole numbers for quantities received.")
                    received[line.id] = qty
                    raw_cost = request.form.get(f"cost_{line.id}", "").strip()
                    if raw_cost:
                        try:
                            costs[line.id] = float(raw_cost)
                        except ValueError:
                            raise PurchaseOrderError("Unit costs must be numbers.") from None
                units = receive_order(db.session, user, order, received, costs)
                flash(f"Received {units} unit{'' if units == 1 else 's'}. Stock and average costs are updated.", "success")
            else:
                raise PurchaseOrderError("Unknown action.")
        except PurchaseOrderError as exc:
            db.session.rollback()
            flash(str(exc), "error")
        return redirect(url_for("purchases.order_detail", order_id=order_id))
    return render_template("pages/purchase_order.html", order=order, status_labels=STATUS_LABELS,
                           active_page="purchases")
