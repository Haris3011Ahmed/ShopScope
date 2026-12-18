"""Suppliers (stock staff and owners) and customers (cashiers and owners)."""
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from sqlalchemy import func, select

from app.extensions import db
from app.models import Customer, Purchase, PurchaseOrder, Sale, Supplier
from app.routes.helpers import csv_response, guard
from app.services.analytics_service import AnalyticsError, customer_totals
from app.services.inventory_service import list_products
from app.services.partner_service import (
    PartnerError,
    customer_values,
    list_customers,
    list_suppliers,
    save_customer,
    save_supplier,
    supplier_stats,
    supplier_values,
)
from app.services.sales_service import list_sales
from app.services.store_service import store_timezone

partners_bp = Blueprint("partners", __name__)
SUPPLIER_ROLES = ("owner", "stock_keeper")
CUSTOMER_ROLES = ("owner", "cashier")


@partners_bp.route("/suppliers", methods=["GET", "POST"])
def suppliers():
    denied = guard(*SUPPLIER_ROLES)
    if denied:
        return denied
    if request.method == "POST":
        try:
            supplier = save_supplier(db.session, supplier_values(request.form))
            flash(f"Supplier {supplier.name} added.", "success")
            return redirect(url_for("partners.suppliers"))
        except PartnerError as exc:
            db.session.rollback()
            flash(str(exc), "error")
    show_all = request.args.get("all") == "1"
    return render_template("pages/suppliers.html", suppliers=list_suppliers(db.session, include_inactive=show_all),
                           stats=supplier_stats(db.session), show_all=show_all, form=request.form,
                           active_page="suppliers")


@partners_bp.route("/suppliers/<int:supplier_id>", methods=["GET", "POST"])
def supplier_detail(supplier_id):
    denied = guard(*SUPPLIER_ROLES)
    if denied:
        return denied
    supplier = db.session.get(Supplier, supplier_id)
    if supplier is None:
        flash("Supplier not found.", "error")
        return redirect(url_for("partners.suppliers"))
    if request.method == "POST":
        if request.form.get("action") == "toggle":
            supplier.is_active = not supplier.is_active
            db.session.commit()
            flash(f"{supplier.name} {'reactivated' if supplier.is_active else 'archived'}.", "success")
            return redirect(url_for("partners.supplier_detail", supplier_id=supplier_id))
        try:
            save_supplier(db.session, supplier_values(request.form), supplier)
            flash("Supplier details saved.", "success")
            return redirect(url_for("partners.supplier_detail", supplier_id=supplier_id))
        except PartnerError as exc:
            db.session.rollback()
            flash(str(exc), "error")
    purchases = list(db.session.execute(select(Purchase).where(Purchase.supplier_id == supplier_id)
                                        .order_by(Purchase.id.desc()).limit(50)).scalars())
    orders = list(db.session.execute(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)
                                     .order_by(PurchaseOrder.id.desc()).limit(20)).unique().scalars())
    return render_template("pages/supplier_detail.html", supplier=supplier, purchases=purchases, orders=orders,
                           products=list_products(db.session, supplier_id=supplier_id),
                           stats=supplier_stats(db.session).get(supplier_id, {}), active_page="suppliers")


@partners_bp.route("/customers", methods=["GET", "POST"])
def customers():
    denied = guard(*CUSTOMER_ROLES)
    if denied:
        return denied
    if request.method == "POST":
        try:
            customer = save_customer(db.session, customer_values(request.form))
            flash(f"Customer {customer.name} added.", "success")
            return redirect(url_for("partners.customer_detail", customer_id=customer.id))
        except PartnerError as exc:
            db.session.rollback()
            flash(str(exc), "error")
    search = request.args.get("search", "").strip()
    rows = list_customers(db.session, search or None)
    try:
        totals = customer_totals(db.session, store_timezone())
    except AnalyticsError:
        totals = {}
    last_visit = dict(db.session.execute(select(Sale.customer_id, func.max(Sale.created_at))
                                         .where(Sale.customer_id.is_not(None)).group_by(Sale.customer_id)).all())
    if request.args.get("format") == "csv":
        return csv_response("customers.csv", ["name", "phone", "email", "visits", "spent_excl_tax", "last_visit"],
                            [[c.name, c.phone or "", c.email or "", totals.get(c.id, {}).get("receipts", 0),
                              totals.get(c.id, {}).get("revenue", 0), last_visit[c.id].isoformat() if c.id in last_visit else ""]
                             for c in rows])
    rows.sort(key=lambda c: totals.get(c.id, {}).get("revenue", 0), reverse=True)
    return render_template("pages/customers.html", customers=rows, totals=totals, last_visit=last_visit, search=search,
                           form=request.form, active_page="customers")


@partners_bp.route("/customers/<int:customer_id>", methods=["GET", "POST"])
def customer_detail(customer_id):
    denied = guard(*CUSTOMER_ROLES)
    if denied:
        return denied
    customer = db.session.get(Customer, customer_id)
    if customer is None:
        flash("Customer not found.", "error")
        return redirect(url_for("partners.customers"))
    if request.method == "POST":
        try:
            save_customer(db.session, customer_values(request.form), customer)
            flash("Customer details saved.", "success")
            return redirect(url_for("partners.customer_detail", customer_id=customer_id))
        except PartnerError as exc:
            db.session.rollback()
            flash(str(exc), "error")
    sales = list_sales(db.session, tz_name=store_timezone(), customer_id=customer_id, limit=100)
    spent = round(sum(s["total_amount"] for s in sales), 2)
    favourites: dict[str, int] = {}
    for sale in sales:
        for item in sale["items"]:
            favourites[item["product_name"]] = favourites.get(item["product_name"], 0) + item["quantity"]
    top = sorted(favourites.items(), key=lambda kv: kv[1], reverse=True)[:8]
    return render_template("pages/customer_detail.html", customer=customer, sales=sales, spent=spent, top=top,
                           active_page="customers")


@partners_bp.get("/api/customers")
def customer_search():
    """Customer picker at the till."""
    denied = guard(*CUSTOMER_ROLES)
    if denied:
        return jsonify({"error": "Sign in first."}), 401
    term = request.args.get("q", "").strip()
    rows = list_customers(db.session, term or None, limit=8)
    return jsonify([{"id": c.id, "name": c.name, "phone": c.phone or ""} for c in rows])


@partners_bp.post("/api/customers")
def customer_quick_add():
    denied = guard(*CUSTOMER_ROLES)
    if denied:
        return jsonify({"error": "Sign in first."}), 401
    payload = request.get_json(silent=True) or {}
    try:
        customer = save_customer(db.session, customer_values(payload))
    except PartnerError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    return jsonify({"id": customer.id, "name": customer.name, "phone": customer.phone or ""}), 201
